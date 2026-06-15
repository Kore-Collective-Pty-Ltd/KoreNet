namespace Common.Fabric.Configuration;

/// <summary>
/// Canonical sovereign tier for all KoreNet portals, hubs, modules, and services.
/// </summary>
public static class SovereignTierProfile
{
    public const string TierId =
        "primeval-grandmaster-omega-ultra-prime-infinity-plus-plus-plus-apex-sovereign-quantum-global-audit";

    public const string DisplayName =
        "World Expert Enterprise Military Primeval Grandmaster Omega Ultra Prime Infinity+++ Apex Sovereign Quantum Global Audit";

    public const string Edition = DisplayName + " M365 Certified";

    public const string PassportTier =
        "PRIMEVAL_GRANDMASTER_OMEGA_ULTRA_PRIME_INFINITY_PLUS_PLUS_PLUS_APEX_SOVEREIGN_QUANTUM_GLOBAL_AUDIT";

    public const string OrchestrationLevel = "Military";

    public static readonly string[] Modes =
    {
        "world", "expert", "enterprise", "military", "primeval", "grandmaster",
        "omega-ultra", "prime-infinity+++", "apex-sovereign", "quantum-global-audit"
    };

    public static readonly string[] AuditTiers =
    {
        "WORLD", "EXPERT", "ENTERPRISE", "MILITARY", "PRIMEVAL", "GRANDMASTER",
        "OMEGA", "ULTRA", "PRIME_INFINITY+++", "APEX_SOVEREIGN", "QUANTUM_GLOBAL_AUDIT", "M365_CERTIFIED"
    };

    public static object ToApiPayload() => new
    {
        tierId = TierId,
        displayName = DisplayName,
        edition = Edition,
        passportTier = PassportTier,
        orchestrationLevel = OrchestrationLevel,
        modes = Modes,
        auditTiers = AuditTiers,
        worldMode = true,
        expertMode = true,
        enterpriseMode = true,
        militaryMode = true,
        primevalMode = true,
        grandmasterMode = true,
        omegaUltraMode = true,
        primeInfinityPlusPlusPlusMode = true,
        apexSovereignMode = true,
        quantumGlobalAuditMode = true,
        m365CertificationEnabled = true,
        timestamp = DateTime.UtcNow
    };
}
