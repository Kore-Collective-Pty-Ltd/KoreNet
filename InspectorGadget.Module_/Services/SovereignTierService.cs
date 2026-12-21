using Common.Fabric.Configuration;

namespace InspectorGadget.Module.Services;

/// <summary>
/// A single sovereign-tier capability mode and whether it is currently active.
/// </summary>
/// <param name="Key">The environment/config key that drives the mode.</param>
/// <param name="Name">The canonical tier name.</param>
/// <param name="Enabled">Whether the mode is currently enabled.</param>
public sealed record SovereignTierMode(string Key, string Name, bool Enabled);

/// <summary>
/// The fully-resolved sovereign-tier status for the InspectorGadget module.
/// </summary>
public sealed record SovereignTierStatus(
    string Module,
    string Version,
    string TierId,
    string Profile,
    bool AllTiersActive,
    IReadOnlyList<SovereignTierMode> Modes,
    IReadOnlyList<string> ActiveTiers,
    IReadOnlyList<string> InactiveTiers,
    object CanonicalProfile,
    DateTime TimestampUtc);

/// <summary>
/// Resolves and reports the sovereign-tier profile that gadget.korenet.cloud
/// is deployed with. Fully implemented — reads live configuration/environment
/// flags and combines them with the canonical <see cref="SovereignTierProfile"/>.
/// </summary>
public interface ISovereignTierService
{
    /// <summary>Resolve the current sovereign-tier status from live configuration.</summary>
    SovereignTierStatus GetStatus();

    /// <summary>
    /// Returns <c>true</c> only when every declared sovereign tier is active
    /// (fail-closed posture — a missing tier reports as inactive, never assumed on).
    /// </summary>
    bool AllTiersActive();
}

/// <summary>
/// Configuration-driven implementation of <see cref="ISovereignTierService"/>.
/// </summary>
public sealed class SovereignTierService : ISovereignTierService
{
    // Ordered set of sovereign tiers this deployment is provisioned with.
    // Each maps a config/env flag to its canonical tier name.
    private static readonly (string Key, string Name)[] TierDefinitions =
    {
        ("QUANTUM_MASTER_SOVEREIGN", "quantum-master-sovereign"),
        ("QUANTUM_SOVEREIGN", "quantum-sovereign"),
        ("APEX_ELITE", "apex-elite"),
        ("ETERNAL", "eternal"),
        ("SUPREME", "supreme"),
        ("OMEGA777_ENABLED", "omega777"),
    };

    private const string ModuleName = "InspectorGadget";
    private const string ModuleVersion = "7.7.7";
    private const string DefaultTierId = "quantum-master-sovereign";

    private readonly IConfiguration _configuration;
    private readonly ILogger<SovereignTierService> _logger;

    public SovereignTierService(IConfiguration configuration, ILogger<SovereignTierService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    /// <inheritdoc />
    public SovereignTierStatus GetStatus()
    {
        var modes = TierDefinitions
            .Select(t => new SovereignTierMode(t.Key, t.Name, ReadFlag(t.Key)))
            .ToList();

        var active = modes.Where(m => m.Enabled).Select(m => m.Name).ToList();
        var inactive = modes.Where(m => !m.Enabled).Select(m => m.Name).ToList();
        var allActive = inactive.Count == 0;

        var tierId = ResolveTierId();
        var profile = ResolveProfile();

        if (!allActive)
        {
            _logger.LogWarning(
                "Sovereign-tier posture incomplete for {Module}: inactive tiers = {Inactive}",
                ModuleName, string.Join(",", inactive));
        }

        return new SovereignTierStatus(
            Module: ModuleName,
            Version: ModuleVersion,
            TierId: tierId,
            Profile: profile,
            AllTiersActive: allActive,
            Modes: modes,
            ActiveTiers: active,
            InactiveTiers: inactive,
            CanonicalProfile: SovereignTierProfile.ToApiPayload(),
            TimestampUtc: DateTime.UtcNow);
    }

    /// <inheritdoc />
    public bool AllTiersActive() => TierDefinitions.All(t => ReadFlag(t.Key));

    private string ResolveTierId()
    {
        var configured = _configuration["SOVEREIGN_TIER"];
        return string.IsNullOrWhiteSpace(configured) ? DefaultTierId : configured.Trim();
    }

    private string ResolveProfile()
    {
        var configured = _configuration["SOVEREIGN_PROFILE"];
        return string.IsNullOrWhiteSpace(configured)
            ? string.Join(' ', TierDefinitions.Select(t => t.Name))
            : configured.Trim();
    }

    private bool ReadFlag(string key)
    {
        var raw = _configuration[key];
        if (string.IsNullOrWhiteSpace(raw))
        {
            return false;
        }

        raw = raw.Trim();
        return raw.Equals("true", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("1", StringComparison.Ordinal)
            || raw.Equals("enabled", StringComparison.OrdinalIgnoreCase)
            || raw.Equals("yes", StringComparison.OrdinalIgnoreCase);
    }
}
