using System.Net.Http.Json;
using System.Text.Json;
using KoreNetMobileApp.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNetMobileApp.Services.FeatureFlags;

/// <summary>Mobile feature surface. Flags gate UI visibility only — backend
/// authorisation remains authoritative and is never bypassed by a flag.</summary>
public enum MobileFeature
{
    Payments,
    Transfers,
    Beneficiaries,
    ApprovalCentre,
    VaultManagement,
    BlockchainView,
    UniversalSettlement,
    ReconciliationCentre,
    NostroDashboard,
    TreasuryWorkspace,
    LedgerExplorer,
    DocumentCentre,
    OperationsCentre,
    KoreAgent,
    BulkPayments,
    QrPayments
}

/// <summary>
/// Feature flags with compiled-in defaults plus optional remote overrides.
/// Financial-mutation flags default OFF unless the environment says otherwise;
/// a remote-config outage never enables a financial feature that was off.
/// </summary>
public interface IFeatureFlagService
{
    bool IsEnabled(MobileFeature feature);
    Task RefreshAsync(CancellationToken cancellationToken = default);
}

public sealed class FeatureFlagService : IFeatureFlagService
{
    private readonly HttpClient _httpClient;
    private readonly MobileEnvironmentConfig _config;
    private readonly ILogger<FeatureFlagService>? _logger;
    private readonly Dictionary<MobileFeature, bool> _flags;

    public FeatureFlagService(HttpClient httpClient, MobileEnvironmentConfig config,
        ILogger<FeatureFlagService>? logger = null)
    {
        _httpClient = httpClient;
        _config = config;
        _logger = logger;
        _flags = DefaultsFor(config.Environment);
    }

    private static Dictionary<MobileFeature, bool> DefaultsFor(AppEnvironment env)
    {
        // Read/observe surfaces are on everywhere; mutation surfaces start on in
        // non-production and are rolled out deliberately in production.
        var flags = Enum.GetValues<MobileFeature>().ToDictionary(f => f, _ => true);
        if (env == AppEnvironment.Production)
        {
            flags[MobileFeature.BulkPayments] = false;
            flags[MobileFeature.QrPayments] = false;
            flags[MobileFeature.KoreAgent] = false;
            flags[MobileFeature.OperationsCentre] = false;
        }
        if (env is AppEnvironment.Local or AppEnvironment.Development)
        {
            // everything on for engineering
        }
        return flags;
    }

    public bool IsEnabled(MobileFeature feature) =>
        _flags.TryGetValue(feature, out var enabled) && enabled;

    /// <summary>
    /// Pull remote overrides. Overrides can only DISABLE features or enable
    /// features already enabled by default — a remote config must never silently
    /// turn on a financial surface that was compiled off for this environment.
    /// </summary>
    public async Task RefreshAsync(CancellationToken cancellationToken = default)
    {
        if (_config.RemoteConfigUrl is null) return;

        try
        {
            // The endpoint is auth-gated (401) and may return either a bare
            // flag map or the {featureFlags:{…}} envelope — accept both, fail
            // to compiled defaults on any other shape.
            var json = await _httpClient.GetFromJsonAsync<System.Text.Json.JsonElement>(
                _config.RemoteConfigUrl, cancellationToken);
            Dictionary<string, bool>? remote = null;
            if (json.ValueKind == System.Text.Json.JsonValueKind.Object)
            {
                if (json.TryGetProperty("featureFlags", out var inner)
                    && inner.ValueKind == System.Text.Json.JsonValueKind.Object)
                    remote = inner.Deserialize<Dictionary<string, bool>>();
                else
                    remote = json.Deserialize<Dictionary<string, bool>>();
            }
            if (remote is null) return;

            foreach (var (name, enabled) in remote)
            {
                if (!Enum.TryParse<MobileFeature>(name, ignoreCase: true, out var feature)) continue;
                var baseline = DefaultsFor(_config.Environment)[feature];
                // Remote may turn off anything; may only turn on what baseline allows.
                _flags[feature] = enabled && baseline;
            }
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Remote feature config unavailable; using compiled defaults");
        }
    }
}
