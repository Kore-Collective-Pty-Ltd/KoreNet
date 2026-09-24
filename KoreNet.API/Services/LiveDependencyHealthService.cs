using global::Common.Fabric.Services;
using KoreNet.API.Services.Ecosystem;
using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Integration;
using KoreNet.PreGenesisReadiness.Core.Interfaces;

namespace KoreNet.API.Services;

public interface ILiveDependencyHealthService
{
    Task<LiveHealthProbeResult> ProbeHealthAsync(string serviceName, CancellationToken ct = default);
    Task<LiveHealthProbeResult> ProbeReadinessAsync(string serviceName, CancellationToken ct = default);
}

public sealed class LiveHealthProbeResult
{
    public bool Healthy { get; init; }
    public bool Ready { get; init; }
    public object Payload { get; init; } = new { };
}

public sealed class LiveDependencyHealthService : ILiveDependencyHealthService
{
    private static readonly HashSet<string> CryptoServices = new(StringComparer.OrdinalIgnoreCase)
    {
        "Blockchain", "CrossChain", "KoreBridgeRelay", "ProductionCrypto", "CryptoWithdrawal",
        "CryptoHost", "Dex", "Exchange", "Vault", "Treasury", "Settlement", "PayBlockX", "PayLockX"
    };

    private static readonly HashSet<string> ControlPlaneServices = new(StringComparer.OrdinalIgnoreCase)
    {
        "GodmodeOrchestrator",
        "GBCCOpsDashboard",
        "SovereignGlobalStack",
        "SovereignEcosystem"
    };

    private readonly IAuthServiceHealthProbe _authProbe;
    private readonly IEcosystemApexOrchestrationService _ecosystem;
    private readonly IFleetSovereignStackOrchestrationService _fleetSovereign;
    private readonly IGovernanceStatusProvider _governance;
    private readonly IKoreBridgeCrossChainClient? _koreBridge;
    private readonly ICryptoWithdrawalReadinessService? _withdrawalReadiness;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<LiveDependencyHealthService> _logger;

    public LiveDependencyHealthService(
        IAuthServiceHealthProbe authProbe,
        IEcosystemApexOrchestrationService ecosystem,
        IFleetSovereignStackOrchestrationService fleetSovereign,
        IGovernanceStatusProvider governance,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<LiveDependencyHealthService> logger,
        IKoreBridgeCrossChainClient? koreBridge = null,
        ICryptoWithdrawalReadinessService? withdrawalReadiness = null)
    {
        _authProbe = authProbe;
        _ecosystem = ecosystem;
        _fleetSovereign = fleetSovereign;
        _governance = governance;
        _koreBridge = koreBridge;
        _withdrawalReadiness = withdrawalReadiness;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public Task<LiveHealthProbeResult> ProbeHealthAsync(string serviceName, CancellationToken ct = default) =>
        ProbeInternalAsync(serviceName, readiness: false, ct);

    public Task<LiveHealthProbeResult> ProbeReadinessAsync(string serviceName, CancellationToken ct = default) =>
        ProbeInternalAsync(serviceName, readiness: true, ct);

    private async Task<LiveHealthProbeResult> ProbeInternalAsync(
        string serviceName,
        bool readiness,
        CancellationToken ct)
    {
        var correlationId = $"HEALTH-{serviceName}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        var checks = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase);

        if (ControlPlaneServices.Contains(serviceName) && !readiness)
        {
            return await ProbeControlPlaneHealthAsync(serviceName, checks, ct);
        }

        var auth = await _authProbe.ProbeAsync(serviceName, ct: ct);
        checks["lick"] = auth.LickAvailable ? "OK" : auth.LickError ?? "UNAVAILABLE";
        checks["visibility"] = auth.VisibilityAvailable ? auth.OverallHealth ?? "OK" : auth.VisibilityError ?? "UNAVAILABLE";
        checks["tenant"] = auth.TenantConfigured ? "CONFIGURED" : "MISSING";

        try
        {
            var sentinel = await _governance.GetSentinelStateAsync(ct);
            checks["sentinel"] = sentinel.IsArmed ? sentinel.Mode : $"DISARMED:{sentinel.Mode}";
        }
        catch (Exception ex)
        {
            checks["sentinel"] = $"ERROR:{ex.Message}";
        }

        EcosystemHealthReport? ecosystem = null;
        try
        {
            ecosystem = await _ecosystem.ProbeEcosystemHealthAsync(correlationId, ct);
            checks["ecosystem"] = ecosystem.OverallStatus;
            checks["ecosystem_healthy"] = ecosystem.HealthyCount;
            checks["ecosystem_total"] = ecosystem.TotalModules;
        }
        catch (Exception ex)
        {
            checks["ecosystem"] = $"ERROR:{ex.Message}";
        }

        if (_koreBridge != null && CryptoServices.Contains(serviceName))
        {
            try
            {
                var koreBridgeReachable = await _koreBridge.HealthAsync(ct);
                checks["korebridge"] = koreBridgeReachable ? "REACHABLE" : "UNREACHABLE";
            }
            catch (Exception ex)
            {
                checks["korebridge"] = $"ERROR:{ex.Message}";
            }
        }

        if (readiness && _withdrawalReadiness != null && CryptoServices.Contains(serviceName))
        {
            var required = _configuration.GetValue("Ethereum:WithdrawalRequiredKusdv2", 387600d);
            var corridor = await _withdrawalReadiness.AssessAsync(required, ct);
            foreach (var kv in corridor.Checks)
                checks[$"corridor_{kv.Key}"] = kv.Value;

            if (!corridor.Ready)
            {
                return new LiveHealthProbeResult
                {
                    Healthy = false,
                    Ready = false,
                    Payload = new
                    {
                        success = false,
                        service = serviceName,
                        ready = false,
                        reason = corridor.Blocker,
                        checks,
                        timestamp = DateTime.UtcNow
                    }
                };
            }
        }

        if (readiness && !ControlPlaneServices.Contains(serviceName))
        {
            try
            {
                var monitor = await _fleetSovereign.MonitorAsync(
                    new FleetSovereignStackRequest
                    {
                        CorrelationId = correlationId,
                        FailClosed = true,
                        IncludeControlPlanes = true
                    }, ct);
                checks["fleet"] = monitor.OverallStatus;
                checks["fleet_fail_closed"] = monitor.FailClosed;
                if (monitor.FailClosed)
                    return Fail(serviceName, checks, monitor.OverallStatus);
            }
            catch (Exception ex)
            {
                checks["fleet"] = $"ERROR:{ex.Message}";
                return Fail(serviceName, checks, ex.Message);
            }
        }
        else if (readiness && ControlPlaneServices.Contains(serviceName))
        {
            checks["fleet"] = "control_plane_skipped";
        }

        var moduleProbe = await ProbeMappedModuleAsync(serviceName, ct);
        if (moduleProbe != null)
            checks["module_probe"] = moduleProbe;

        var bridgeOk = !checks.TryGetValue("korebridge", out var bridgeVal)
            || string.Equals(bridgeVal?.ToString(), "REACHABLE", StringComparison.Ordinal);

        var healthy = auth.Status == "healthy"
            && (ecosystem == null || ecosystem.OverallStatus != "UNAVAILABLE")
            && bridgeOk;

        if (!healthy)
            return Fail(serviceName, checks, auth.Status);

        return new LiveHealthProbeResult
        {
            Healthy = true,
            Ready = readiness,
            Payload = new
            {
                success = true,
                service = serviceName,
                status = readiness ? "ready" : auth.Status,
                ready = readiness,
                checks,
                timestamp = DateTime.UtcNow
            }
        };
    }

    private async Task<LiveHealthProbeResult> ProbeControlPlaneHealthAsync(
        string serviceName,
        Dictionary<string, object> checks,
        CancellationToken ct)
    {
        checks["sovereignAuthority"] = EnvConfigured("KORENET_SOVEREIGN_AUTHORITY");
        checks["godmodeToggle"] = string.Equals(
            Environment.GetEnvironmentVariable("KORENET_GODMODE_TOGGLE"),
            "ON",
            StringComparison.OrdinalIgnoreCase)
            ? "ON"
            : "off_or_missing";
        checks["lickHmacKey"] = EnvConfigured("KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY", "UNIVERSAL_LICK_HMAC_KEY");
        checks["pnrPreflightUrl"] = EnvConfigured("PNR_PREFLIGHT_URL");
        checks["omega777"] = EnvConfigured("OMEGA777_ENABLED");
        checks["stackMode"] = Environment.GetEnvironmentVariable("SOVEREIGN_STACK_MODE") ?? "unset";

        try
        {
            var auth = await _authProbe.ProbeAsync(serviceName, ct: ct);
            checks["lick"] = auth.LickAvailable ? "OK" : auth.LickError ?? "UNAVAILABLE";
            checks["visibility"] = auth.VisibilityAvailable
                ? auth.OverallHealth ?? "OK"
                : auth.VisibilityError ?? "UNAVAILABLE";
            checks["tenant"] = auth.TenantConfigured ? "CONFIGURED" : "MISSING";
        }
        catch (Exception ex)
        {
            checks["auth_probe"] = $"ERROR:{ex.Message}";
        }

        if (string.Equals(serviceName, "GBCCOpsDashboard", StringComparison.Ordinal))
        {
            var gbccEndpoint = ResolveEnv(
                "GBCCOPSDASHBOARD_ENDPOINT",
                "GBCC_ENDPOINT",
                "GlobalBankLedgerSync:GbccEndpoint",
                "GlobalRestrictionRevocation:GbccEndpoint");
            checks["moduleEndpoint"] = string.IsNullOrWhiteSpace(gbccEndpoint) ? "missing" : "configured";
            var moduleProbe = await ProbeMappedModuleAsync(serviceName, ct);
            if (moduleProbe != null)
                checks["module_probe"] = moduleProbe;
        }

        if (string.Equals(serviceName, "GodmodeOrchestrator", StringComparison.Ordinal))
        {
            var godmodeOk = checks["godmodeToggle"]?.ToString() == "ON"
                && checks["sovereignAuthority"]?.ToString() == "configured";
            if (!godmodeOk)
                return Fail(serviceName, checks, "GODMODE_AUTHORITY_NOT_ARMED");
        }

        var healthy = checks.GetValueOrDefault("lickHmacKey")?.ToString() == "configured"
            && checks.GetValueOrDefault("sovereignAuthority")?.ToString() == "configured";

        if (string.Equals(serviceName, "GBCCOpsDashboard", StringComparison.Ordinal)
            && checks.GetValueOrDefault("moduleEndpoint")?.ToString() == "missing")
        {
            healthy = false;
        }

        if (!healthy)
            return Fail(serviceName, checks, "CONTROL_PLANE_NOT_CONFIGURED");

        return new LiveHealthProbeResult
        {
            Healthy = true,
            Ready = false,
            Payload = new
            {
                success = true,
                service = serviceName,
                status = "healthy",
                ready = false,
                checks,
                timestamp = DateTime.UtcNow
            }
        };
    }

    private static string EnvConfigured(params string[] keys)
    {
        foreach (var key in keys)
        {
            var value = Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(value))
                return "configured";
            var fromConfig = key.Contains(':') ? null : Environment.GetEnvironmentVariable(key.Replace("__", ":"));
            if (!string.IsNullOrWhiteSpace(fromConfig))
                return "configured";
        }
        return "missing";
    }

    private async Task<object?> ProbeMappedModuleAsync(string serviceName, CancellationToken ct)
    {
        var url = ResolveModuleHealthUrl(serviceName);
        if (string.IsNullOrWhiteSpace(url))
            return null;

        try
        {
            var client = _httpClientFactory.CreateClient("EcosystemHealthProbe");
            client.Timeout = TimeSpan.FromSeconds(6);
            using var response = await client.GetAsync(url, ct);
            return new
            {
                url,
                statusCode = (int)response.StatusCode,
                reachable = response.IsSuccessStatusCode
                    || response.StatusCode == System.Net.HttpStatusCode.Unauthorized
                    || response.StatusCode == System.Net.HttpStatusCode.Forbidden
            };
        }
        catch (Exception ex)
        {
            return new { url, reachable = false, error = ex.Message };
        }
    }

    private string? ResolveModuleHealthUrl(string serviceName)
    {
        var key = serviceName switch
        {
            "PayBlockX" => "EcosystemServices:PayBlockX:Url",
            "PayLockX" => "EcosystemServices:PayLockX:Url",
            "Treasury" or "KoreTreasury" => "EcosystemServices:KoreTreasury:Url",
            "Dex" or "Exchange" => "EcosystemServices:KoreExchange:Url",
            "CryptoHost" => "EcosystemServices:CryptoHost:Url",
            "Bonds" => "EcosystemServices:KoreBonds:Url",
            "Settlement" => "EcosystemServices:KoreSettlement:Url",
            _ => null
        };

        if (string.Equals(serviceName, "GBCCOpsDashboard", StringComparison.Ordinal))
        {
            var gbccEndpoint = ResolveEnv(
                "GBCCOPSDASHBOARD_ENDPOINT",
                "GBCC_ENDPOINT",
                "GlobalBankLedgerSync:GbccEndpoint",
                "GlobalRestrictionRevocation:GbccEndpoint");
            return string.IsNullOrWhiteSpace(gbccEndpoint) ? null : $"{gbccEndpoint.TrimEnd('/')}/health";
        }

        if (key == null)
            return null;

        var baseUrl = _configuration[key];
        return string.IsNullOrWhiteSpace(baseUrl) ? null : $"{baseUrl.TrimEnd('/')}/health";
    }

    private string? ResolveEnv(params string[] keys)
    {
        foreach (var key in keys)
        {
            var fromEnv = Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(fromEnv))
                return fromEnv;

            var fromConfig = _configuration[key.Replace("__", ":")];
            if (!string.IsNullOrWhiteSpace(fromConfig))
                return fromConfig;
        }

        return null;
    }

    private static LiveHealthProbeResult Fail(
        string serviceName,
        Dictionary<string, object> checks,
        string reason) =>
        new()
        {
            Healthy = false,
            Ready = false,
            Payload = new
            {
                success = false,
                service = serviceName,
                status = "unhealthy",
                ready = false,
                reason,
                checks,
                timestamp = DateTime.UtcNow
            }
        };
}
