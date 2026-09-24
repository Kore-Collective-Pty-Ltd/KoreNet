using Common.Fabric.Configuration;

namespace ExchangeLiquidity.Module.Services;

/// <summary>A single sovereign-tier capability mode and whether it is active.</summary>
public sealed record SovereignTierMode(string Key, string Name, bool Enabled);

/// <summary>The fully-resolved sovereign-tier status for this module.</summary>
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

/// <summary>Resolves and reports the sovereign-tier profile from live configuration.</summary>
public interface ISovereignTierService
{
    SovereignTierStatus GetStatus();
    bool AllTiersActive();
}

/// <summary>Configuration-driven sovereign-tier resolver (fail-closed).</summary>
public sealed class SovereignTierService : ISovereignTierService
{
    private static readonly (string Key, string Name)[] TierDefinitions =
    {
        ("QUANTUM_MASTER_SOVEREIGN", "quantum-master-sovereign"),
        ("QUANTUM_SOVEREIGN", "quantum-sovereign"),
        ("APEX_ELITE", "apex-elite"),
        ("ETERNAL", "eternal"),
        ("SUPREME", "supreme"),
        ("OMEGA777_ENABLED", "omega777"),
    };

    private const string ModuleName = "ExchangeLiquidity";
    private const string ModuleVersion = "7.7.7";
    private const string DefaultTierId = "quantum-master-sovereign";

    private readonly IConfiguration _configuration;
    private readonly ILogger<SovereignTierService> _logger;

    public SovereignTierService(IConfiguration configuration, ILogger<SovereignTierService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public SovereignTierStatus GetStatus()
    {
        var modes = TierDefinitions
            .Select(t => new SovereignTierMode(t.Key, t.Name, ReadFlag(t.Key)))
            .ToList();

        var active = modes.Where(m => m.Enabled).Select(m => m.Name).ToList();
        var inactive = modes.Where(m => !m.Enabled).Select(m => m.Name).ToList();
        var allActive = inactive.Count == 0;

        if (!allActive)
        {
            _logger.LogWarning(
                "Sovereign-tier posture incomplete for {Module}: inactive tiers = {Inactive}",
                ModuleName, string.Join(",", inactive));
        }

        return new SovereignTierStatus(
            ModuleName, ModuleVersion, ResolveTierId(), ResolveProfile(),
            allActive, modes, active, inactive,
            SovereignTierProfile.ToApiPayload(), DateTime.UtcNow);
    }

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
