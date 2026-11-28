using System.Text.Json;
using KoreNet.AzureSql.Entities.Omega;
using KoreNet.OmegaEngine.EndState;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// The twenty Omega certification profiles (directive §3), seeded with what the
/// brownfield repository scan actually found.
/// </summary>
/// <remarks>
/// Statuses are seeded DISCOVERED where repository components exist for the
/// capability and NOT_DISCOVERED where none do — the discovery is real, not
/// aspirational. The engine derives anything further from evidence; a profile
/// seeded DISCOVERED has a source path recorded in
/// <see cref="OmegaCapability.SourceRepositories"/>, which is the same standard
/// the gap matrix applied: an artefact that exists is discovered, a name that
/// does not appear is not.
/// </remarks>
public static class OmegaSeedProfiles
{
    private sealed record Profile(
        string Id, string Name, string Scope, string Owner,
        string[] SourceRepositories, string[] ServiceDependencies,
        string[] InfrastructureDependencies, string InitialStatus);

    private static readonly Profile[] Profiles =
    [
        new("OMEGA-01", "OmegaTranscendental",
            "Architectural evolution and convergence",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaTranscendental.cs",
             "Scripts/execute_omniversal_final_state_5x_parallel80.py"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-02", "OmegaCelestial",
            "Sovereign and institutional federation",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaCelestial.cs",
             "Common.Fabric/Services/CelestialLayerService.cs",
             "Common.Fabric/Services/CelestialQuantumOrchestrator.cs",
             "CelestialQuantumOrchestrator.Module"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-03", "OmegaUltra",
            "Performance and resilience",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaUltra.cs",
             "korenet_infrastructure/orchestration/omega_ultra_ecosystem_orchestrator.py",
             "korenet_infrastructure/services/api_ultra_omega_reliability_engine.py"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-04", "OmegaPrime",
            "Meta-orchestration and governance",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaPrime.cs",
             "Common.Fabric/Services/OmegaPrimeInfinityService.cs",
             "Common.Fabric/Services/OmegaOmegaPrimeInfinityService.cs",
             "KoreOrchestrator.Module/Services/Implementations/OmegaOmegaPrimeInfinityOrchestrationService.cs",
             "config/runbooks/rb-omegaprime-api-rollout-001.yaml",
             "config/runbooks/rb-omegaprime-worker-rollout-001.yaml"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-05", "Omega777",
            "Multidimensional financial orchestration",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/Omega777.cs",
             "korenet-omega777",
             "korenet_infrastructure/services/omega777_sovereign_seal.py",
             "config/fleet/omega777-godmode-eternal-stack.yaml"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-06", "OmegaUnification",
            "Ecosystem interoperability",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaUnification.cs"],
            ["korenet-certification-registry"], [], OmegaStatus.Discovered),
        new("OMEGA-07", "OmegaConvergence",
            "Cross-system state convergence",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaConvergence.cs"],
            ["desired-state-manifest"], [], OmegaStatus.Discovered),
        new("OMEGA-08", "OmegaGenesis",
            "Initialization and activation",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaGenesis.cs",
             "src/KoreNet.Genesis",
             "Scripts/execute_omniversal_final_state_5x_parallel80.py"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-09", "OmegaContinuum",
            "Temporal integrity",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaContinuum.cs"],
            ["event-ledger"], [], OmegaStatus.Discovered),
        new("OMEGA-10", "OmegaNexus",
            "Connectivity and interoperability",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaNexus.cs"],
            ["capability-registry"], [], OmegaStatus.Discovered),
        new("OMEGA-11", "OmegaSingularity",
            "Unified operational state",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaSingularity.cs"],
            ["capability-registry"], [], OmegaStatus.Discovered),
        new("OMEGA-12", "OmegaResonance",
            "Harmonic consistency",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaResonance.cs"],
            ["contract-registry"], [], OmegaStatus.Discovered),
        new("OMEGA-13", "OmegaOmniscience",
            "Observability and intelligence",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaOmniscience.cs"],
            ["capability-registry", "observability-pipeline"], [], OmegaStatus.Discovered),
        new("OMEGA-14", "OmegaSymmetry",
            "Financial accounting integrity",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaSymmetry.cs"],
            ["azure-sql.ledger"], [], OmegaStatus.Discovered),
        new("OMEGA-15", "OmegaEternity",
            "Long-term continuity",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaEternity.cs"],
            ["evidence-registry", "dr-runbook"], [], OmegaStatus.Discovered),
        new("OMEGA-16", "OmegaEquilibrium",
            "Financial stability",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaEquilibrium.cs"],
            ["azure-sql.reconciliation"], [], OmegaStatus.Discovered),
        new("OMEGA-17", "OmegaSynthesis",
            "Knowledge and intelligence",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaSynthesis.cs"],
            ["capability-registry"], [], OmegaStatus.Discovered),
        new("OMEGA-18", "OmegaAutogenesis",
            "Controlled autonomous engineering",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaAutogenesis.cs"],
            ["omega-remediation-queue", "runbook-executor"], [], OmegaStatus.Discovered),
        new("OMEGA-19", "OmegaFull",
            "Completeness verification",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaFull.cs",
             "Common.Fabric/Services/OmegaUltraPrimeInfinityService.cs",
             "config/registry/module-register.vol2.yaml"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-20", "OmegaFinal",
            "Completion and finality verification",
            "kore-engineering",
            ["KoreNet.OmegaEngine/Capabilities/OmegaFinal.cs",
             "Tools/omegafinal-loader", "Tools/omegafinal-verify",
             "Scripts/generate_omega_certification.py",
             "config/fleet/model-registry.omegafinal.yaml",
             ".github/agents/autonomous-operator.agent.md"],
            [], [], OmegaStatus.Discovered),
    ];

    /// <summary>
    /// ABIF connector profiles (directive §14) — seeded under the ABIF scope
    /// so the 20/20 Omega count never conflates them. Only connectors with
    /// real source artefacts are discovered; a manifest or a name alone does
    /// not qualify.
    /// </summary>
    private static readonly Profile[] AbifProfiles =
    [
        new("ABIF-FNB", "FNB Open Banking Connector",
            "FNB Corporate Banking API — discovery, adapter conformance, " +
            "sandbox connectivity and production authorisation",
            "kore-payments",
            ["src/KoreNet.Banking.FNB/FNBIntegrationClient.cs",
             "src/KoreNet.Banking.FNB/KoreNet.Banking.FNB.csproj"],
            ["korenet-certification-registry"],
            ["azure-keyvault.mtls", "fnb-sandbox-endpoint", "fnb-production-endpoint"],
            OmegaStatus.Discovered),
    ];

    /// <summary>The 20 seeded capability profiles.</summary>
    public static IReadOnlyList<OmegaCapability> Build()
    {
        return Profiles.Select(p => new OmegaCapability
        {
            CapabilityId = p.Id,
            Name = p.Name,
            Scope = OmegaScope.Omega,
            CertificationScope = p.Scope,
            Version = "0.0.0-unverified",
            ImplementationOwner = p.Owner,
            ImplementedBy = p.Owner,
            SourceRepositories = JsonSerializer.Serialize(p.SourceRepositories),
            ServiceDependencies = JsonSerializer.Serialize(p.ServiceDependencies),
            InfrastructureDependencies = JsonSerializer.Serialize(p.InfrastructureDependencies),
            ApiContracts = "[]",
            EventContracts = "[]",
            DatabaseDependencies = "[]",
            SecurityRequirements = "[]",
            OperationalRequirements = "[]",
            RequiredTestSuites = "[]",
            RequiredAuditControls = "[]",
            CurrentStatus = p.InitialStatus,
            CreatedAt = DateTimeOffset.UtcNow,
            UpdatedAt = DateTimeOffset.UtcNow,
        }).ToList();
    }

    /// <summary>The seeded ABIF connector profiles (directive §14).</summary>
    public static IReadOnlyList<OmegaCapability> BuildAbif()
    {
        return AbifProfiles.Select(p => new OmegaCapability
        {
            CapabilityId = p.Id,
            Name = p.Name,
            Scope = OmegaScope.Abif,
            CertificationScope = p.Scope,
            Version = "0.0.0-unverified",
            ImplementationOwner = p.Owner,
            ImplementedBy = p.Owner,
            SourceRepositories = JsonSerializer.Serialize(p.SourceRepositories),
            ServiceDependencies = JsonSerializer.Serialize(p.ServiceDependencies),
            InfrastructureDependencies = JsonSerializer.Serialize(p.InfrastructureDependencies),
            ApiContracts = "[]",
            EventContracts = "[]",
            DatabaseDependencies = "[]",
            SecurityRequirements = "[]",
            OperationalRequirements = "[]",
            RequiredTestSuites = "[]",
            RequiredAuditControls = "[]",
            CurrentStatus = p.InitialStatus,
            CreatedAt = DateTimeOffset.UtcNow,
            UpdatedAt = DateTimeOffset.UtcNow,
        }).ToList();
    }

    /// <summary>
    /// The canonical 77-entry capability catalogue
    /// (<see cref="OmegaCapabilityCatalogue"/>) registered as capabilities so
    /// the certification registry covers every probe-able requirement — the
    /// twenty implemented profiles, the directive-numbered OMEGA-21..50
    /// entries, the tier-20 functional requirements and the OMEGA-A01..A17
    /// advanced register — not just the hand-seeded profiles above.
    /// </summary>
    /// <remarks>
    /// Entries overlapping <see cref="Build"/> (OMEGA-01..OMEGA-20) are
    /// skipped by the idempotent inserter, so the richer hand-seeded rows
    /// always win. Status follows the same discovery standard as the
    /// profiles: DISCOVERED where the catalogue records real repository
    /// artefacts (<see cref="OmegaCatalogueEntry.DiscoveredImplementations"/>),
    /// NOT_DISCOVERED otherwise. Capability dependencies map to
    /// <see cref="OmegaCapability.ServiceDependencies"/>; the engine derives
    /// anything further from evidence.
    /// </remarks>
    public static IReadOnlyList<OmegaCapability> BuildCatalogue()
    {
        return OmegaCapabilityCatalogue.All().Select(e => new OmegaCapability
        {
            CapabilityId = e.CatalogueId,
            Name = e.Name,
            Scope = OmegaScope.Omega,
            CertificationScope = e.Scope,
            Version = "0.0.0-unverified",
            ImplementationOwner = "kore-engineering",
            ImplementedBy = e.ImplementedBy ?? "kore-engineering",
            SourceRepositories = JsonSerializer.Serialize(e.DiscoveredImplementations),
            ServiceDependencies = JsonSerializer.Serialize(e.Dependencies),
            InfrastructureDependencies = "[]",
            ApiContracts = "[]",
            EventContracts = "[]",
            DatabaseDependencies = "[]",
            SecurityRequirements = "[]",
            OperationalRequirements = "[]",
            RequiredTestSuites = "[]",
            RequiredAuditControls = "[]",
            CurrentStatus = e.DiscoveredImplementations.Count > 0
                ? OmegaStatus.Discovered
                : OmegaStatus.NotDiscovered,
            CreatedAt = DateTimeOffset.UtcNow,
            UpdatedAt = DateTimeOffset.UtcNow,
        }).ToList();
    }

    /// <summary>The default OMEGA scorecard weight set (directive §10).</summary>
    public static IReadOnlyList<OmegaScorecardWeight> BuildWeights(string updatedBy)
    {
        return OmegaScorecard.Defaults.Select(kv => new OmegaScorecardWeight
        {
            WeightSet = "OMEGA",
            Group = kv.Key,
            Weight = kv.Value.Weight,
            Dimensions = JsonSerializer.Serialize(kv.Value.Dimensions),
            UpdatedBy = updatedBy,
            UpdatedAt = DateTimeOffset.UtcNow,
        }).ToList();
    }
}
