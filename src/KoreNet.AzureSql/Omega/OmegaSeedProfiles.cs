using System.Text.Json;
using KoreNet.AzureSql.Entities.Omega;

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
            ["Scripts/execute_omniversal_final_state_5x_parallel80.py"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-02", "OmegaCelestial",
            "Sovereign and institutional federation",
            "kore-engineering",
            ["Common.Fabric/Services/CelestialLayerService.cs",
             "Common.Fabric/Services/CelestialQuantumOrchestrator.cs",
             "CelestialQuantumOrchestrator.Module"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-03", "OmegaUltra",
            "Performance and resilience",
            "kore-engineering",
            ["korenet_infrastructure/orchestration/omega_ultra_ecosystem_orchestrator.py",
             "korenet_infrastructure/services/api_ultra_omega_reliability_engine.py"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-04", "OmegaPrime",
            "Meta-orchestration and governance",
            "kore-engineering",
            ["Common.Fabric/Services/OmegaPrimeInfinityService.cs",
             "Common.Fabric/Services/OmegaOmegaPrimeInfinityService.cs",
             "KoreOrchestrator.Module/Services/Implementations/OmegaOmegaPrimeInfinityOrchestrationService.cs",
             "config/runbooks/rb-omegaprime-api-rollout-001.yaml",
             "config/runbooks/rb-omegaprime-worker-rollout-001.yaml"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-05", "Omega777",
            "Multidimensional financial orchestration",
            "kore-engineering",
            ["korenet-omega777",
             "korenet_infrastructure/services/omega777_sovereign_seal.py",
             "config/fleet/omega777-godmode-eternal-stack.yaml"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-06", "OmegaUnification",
            "Ecosystem interoperability",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-07", "OmegaConvergence",
            "Cross-system state convergence",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-08", "OmegaGenesis",
            "Initialization and activation",
            "kore-engineering",
            ["src/KoreNet.Genesis",
             "Scripts/execute_omniversal_final_state_5x_parallel80.py"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-09", "OmegaContinuum",
            "Temporal integrity",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-10", "OmegaNexus",
            "Connectivity and interoperability",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-11", "OmegaSingularity",
            "Unified operational state",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-12", "OmegaResonance",
            "Harmonic consistency",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-13", "OmegaOmniscience",
            "Observability and intelligence",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-14", "OmegaSymmetry",
            "Financial accounting integrity",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-15", "OmegaEternity",
            "Long-term continuity",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-16", "OmegaEquilibrium",
            "Financial stability",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-17", "OmegaSynthesis",
            "Knowledge and intelligence",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-18", "OmegaAutogenesis",
            "Controlled autonomous engineering",
            "unassigned", [], [], [], OmegaStatus.NotDiscovered),
        new("OMEGA-19", "OmegaFull",
            "Completeness verification",
            "kore-engineering",
            ["Common.Fabric/Services/OmegaUltraPrimeInfinityService.cs",
             "config/registry/module-register.vol2.yaml"],
            [], [], OmegaStatus.Discovered),
        new("OMEGA-20", "OmegaFinal",
            "Completion and finality verification",
            "kore-engineering",
            ["Tools/omegafinal-loader", "Tools/omegafinal-verify",
             "Scripts/generate_omega_certification.py",
             "config/fleet/model-registry.omegafinal.yaml",
             ".github/agents/autonomous-operator.agent.md"],
            [], [], OmegaStatus.Discovered),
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
