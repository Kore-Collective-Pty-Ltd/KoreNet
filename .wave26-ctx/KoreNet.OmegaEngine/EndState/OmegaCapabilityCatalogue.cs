namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// Cumulative capability tier (§1). Tiers extend lower tiers — a Tier-40
/// estate includes everything in Tiers 20 and 30. The Advanced register (§4)
/// sits beside the numbered tiers, not above them.
/// </summary>
public enum OmegaTier { Omega20 = 20, Omega30 = 30, Omega40 = 40, Omega50 = 50, Advanced = 60 }

/// <summary>
/// One entry in the canonical Omega Capability Registry (§1).
/// <see cref="ImplementedBy"/> is the CapabilityId of the registered
/// IOmegaCapabilityService that backs the requirement — null means no
/// certifiable implementation exists yet and the entry must not be presented
/// as deployed. <see cref="DiscoveredImplementations"/> records real
/// repository modules/agents found during discovery: evidence that work
/// exists, without asserting that it satisfies the requirement.
/// </summary>
public sealed record OmegaCatalogueEntry(
    string CatalogueId,
    string Name,
    OmegaTier Tier,
    string Scope,
    string? ImplementedBy,
    IReadOnlyList<string> DiscoveredImplementations,
    IReadOnlyList<string> Dependencies);

/// <summary>
/// §1 canonical Omega Capability Registry — the target functional catalogue.
///
/// Numbering reconciliation (§1: "preserve any previously approved numbering"):
/// the twenty implemented capability services keep their canonical ids
/// OMEGA-01..OMEGA-20. Directive-numbered entries 21–50 use their directive
/// numbers. Tier-20 functional requirements that have no certifiable service
/// yet carry their functional designation as the CatalogueId (e.g.
/// "OMEGASETTLEMENT") until an implementation earns a canonical number.
/// Advanced capabilities register as OMEGA-A01+ per §4.
///
/// The catalogue declares requirements and records what was discovered; it
/// never asserts that a discovered module satisfies the requirement — that
/// verdict belongs to OmegaOmegaEvaluator over real evidence.
/// </summary>
public static class OmegaCapabilityCatalogue
{
    public static IReadOnlyList<OmegaCatalogueEntry> All() =>
    [
        // ---------- Tier Omega-20 (§1, entries 1–20) ----------
        // Implemented capabilities keep their canonical registry ids.
        E("OMEGA-01", "OmegaTranscendental", OmegaTier.Omega20,
            "Advanced symbolic reasoning, explainable intelligence, knowledge synthesis, strategic decision support",
            "OMEGA-01"),
        E("OMEGA-02", "OmegaCelestial", OmegaTier.Omega20,
            "Global infrastructure coordination, multi-region observability, jurisdictional mapping, strategic resilience",
            "OMEGA-02"),
        E("OMEGA-03", "OmegaUltra", OmegaTier.Omega20,
            "Hyper-scale optimisation and resilience — measured performance and dependency-aware scheduling",
            "OMEGA-03"),
        E("OMEGA-04", "OmegaPrime", OmegaTier.Omega20,
            "Sovereign meta-orchestration — mode-gated operational intelligence",
            "OMEGA-04"),
        E("OMEGA-05", "Omega777", OmegaTier.Omega20,
            "Multidimensional financial orchestration — unified orchestration planning",
            "OMEGA-05"),
        E("OMEGA-06", "OmegaUnification", OmegaTier.Omega20,
            "Identity and namespace unification — alias and conflict resolution",
            "OMEGA-06"),
        E("OMEGA-07", "OmegaConvergence", OmegaTier.Omega20,
            "Cross-system state convergence — desired vs actual reconciliation",
            "OMEGA-07"),
        E("OMEGA-08", "OmegaGenesis", OmegaTier.Omega20,
            "Initialization and activation — genesis readiness and ordered activation",
            "OMEGA-08"),
        E("OMEGA-09", "OmegaContinuum", OmegaTier.Omega20,
            "Temporal integrity — monotonic sequencing and drift detection",
            "OMEGA-09"),
        // Canonical capabilities with no same-named directive requirement —
        // preserved under §1 ("previously approved numbering") and reachable
        // through the requirement entries that map onto them.
        E("OMEGA-10", "OmegaNexus", OmegaTier.Omega20,
            "Connectivity and interoperability — dependency graph integrity",
            "OMEGA-10"),
        E("OMEGA-11", "OmegaSingularity", OmegaTier.Omega20,
            "Unified operational state — worst-case projection across all capabilities",
            "OMEGA-11"),
        E("OMEGA-12", "OmegaResonance", OmegaTier.Omega20,
            "Harmonic consistency — shared contracts bound to one version",
            "OMEGA-12"),
        E("OMEGA-13", "OmegaOmniscience", OmegaTier.Omega20,
            "Observability and intelligence — probe coverage across the estate",
            "OMEGA-13"),
        E("OMEGA-14", "OmegaSymmetry", OmegaTier.Omega20,
            "Financial accounting integrity — double-entry invariant verification",
            "OMEGA-14"),
        E("OMEGA-15", "OmegaEternity", OmegaTier.Omega20,
            "Long-term continuity — retention posture and recovery horizon verification",
            "OMEGA-15"),
        E("OMEGA-16", "OmegaEquilibrium", OmegaTier.Omega20,
            "Financial stability — reconciliation-break posture and stability index",
            "OMEGA-16"),
        E("OMEGA-17", "OmegaSynthesis", OmegaTier.Omega20,
            "Knowledge and intelligence — inverted index over capability metadata",
            "OMEGA-17"),
        E("OMEGA-18", "OmegaAutogenesis", OmegaTier.Omega20,
            "Controlled autonomous engineering — bounded remediation proposal generation",
            "OMEGA-18"),
        // §1 functional requirements without a canonical implementation yet.
        E("OMEGAAUTONOMY", "OmegaAutonomy", OmegaTier.Omega20,
            "Bounded autonomous operation under delegated authority — never uncontrolled execution",
            "OMEGAAUTONOMY", [".github/agents/autonomous-operator.agent.md", "KoreOps.PNR.Module"]),
        E("OMEGAINTELLIGENCE", "OmegaIntelligence", OmegaTier.Omega20,
            "Operational and symbolic intelligence across the estate",
            "OMEGAINTELLIGENCE", ["AfricanAI.Engine", "ALIE.Module", "KoreAI.Integration.Module", "symbolic"]),
        E("OMEGATRUST", "OmegaTrust", OmegaTier.Omega20,
            "Sovereign trust fabric — identity, signature and attestation primitives",
            "OMEGATRUST", ["LICK.Module", "LICKSovereign.Module", "KoreNet.Tools.LickSigner"]),
        E("OMEGASECURITY", "OmegaSecurity", OmegaTier.Omega20,
            "Security enforcement — RBAC/ABAC, policy authorization, least privilege",
            "OMEGASECURITY", ["KoreGuard.Module", "KoreAegis.Module", "KoreSafe.Module", "KoreQuantum.Security", "KoreNet.TransactionGate"]),
        E("OMEGAGOVERNANCE", "OmegaGovernance", OmegaTier.Omega20,
            "Governance, approvals, delegation and institutional mandates",
            "OMEGAGOVERNANCE", ["KoreNet.Governance", "KoreNet.GovernanceDashboard", "KoreApprovals.Module", "governance"]),
        E("OMEGALEDGER", "OmegaLedger", OmegaTier.Omega20,
            "Authoritative ledger integrity — double-entry invariants, common ledger, audit trail",
            "OMEGALEDGER", ["KoreLedger.Module", "KoreNet.Ledger.Core", "Fabric.LedgerApi", "ULL.Module"]),
        E("OMEGASETTLEMENT", "OmegaSettlement", OmegaTier.Omega20,
            "Settlement orchestration and verification — evidence-dependent finality",
            "OMEGASETTLEMENT", ["KoreSettlement.Module", "SettlementClearing.Module", "AtomicSettlement.Module", "PaymentFinality.Module", "KoreIdBankSettlement.Module"],
            ["OMEGALEDGER", "OMEGA-20"]),
        E("OMEGALIQUIDITY", "OmegaLiquidity", OmegaTier.Omega20,
            "Liquidity visibility, nostro positions and rebalancing intelligence",
            "OMEGALIQUIDITY", ["ULL.Module", "ExchangeLiquidity.Module", "LiquidityCard.Module", "NostroManagement.Module", "MoneySupply.Module"]),
        E("OMEGAORCHESTRATION", "OmegaOrchestration", OmegaTier.Omega20,
            "Universal orchestration across services, workflows and agents",
            "OMEGAORCHESTRATION", ["KoreOrchestrator.Module", "KoreOrch.Module", "KoreChain.Orchestration.Module", "orchestration", "orchestration-service"],
            ["OMEGA-05"]),
        E("OMEGAASSURANCE", "OmegaAssurance", OmegaTier.Omega20,
            "Operational assurance — evidence-backed readiness, never health-by-assertion",
            "OMEGAASSURANCE", ["KoreNet.OmegaEngine/Mqsga", "Validation.Module", "Verify.Service", "Quest.Module"]),
        E("OMEGA-19", "OmegaFull", OmegaTier.Omega20,
            "Universal completeness verification — evidence-backed requirement evaluation",
            "OMEGA-19"),
        E("OMEGA-20", "OmegaFinal", OmegaTier.Omega20,
            "Verified completion and finality — per-dimension evidence evaluation",
            "OMEGA-20"),

        // ---------- Tier Omega-30 (§1, entries 21–30) ----------
        E("OMEGA-21", "OmegaFabric", OmegaTier.Omega30,
            "Universal service, event, data and integration fabric",
            "OMEGA-21", ["Fabric.Data", "Fabric.Host", "Fabric.LedgerApi", "KoreMesh.Module", "Common.Fabric"]),
        E("OMEGA-22", "OmegaEdge", OmegaTier.Omega30,
            "Edge infrastructure, distributed workloads and institutional connectivity",
            "OMEGA-22", [".github/agents/csob-sk-edge.agent.md", "k8s-deploy"]),
        E("OMEGA-23", "OmegaGateway", OmegaTier.Omega30,
            "Universal gateway, protocol and rail management",
            "OMEGA-23", ["SwiftGateway.Module", "KoreCardGateway.Module", "EternalGateway.Module", "RegulatoryGateway.Module", "Rails.Module"]),
        E("OMEGA-24", "OmegaWallet", OmegaTier.Omega30,
            "Personal, institutional, treasury, custody and MasterWallet administration",
            "OMEGA-24", ["KoreVault.Module", "KoreVault.Master", "KoreVaultDAO.Module", "UnifiedAccountView.Module"]),
        E("OMEGA-25", "OmegaPipeline", OmegaTier.Omega30,
            "Global Pipelines and Genesis Pipelines management",
            "OMEGA-25", ["pipelines", "Genesis.Reconcile.Service", "GenesisBlock07.Module"]),
        E("OMEGA-26", "OmegaSentinel", OmegaTier.Omega30,
            "Universal monitoring, protection and response — Sentinel master ecosystem",
            "OMEGA-26", ["Sentinel.Module", "Sentinel.Core", "Sentinel.Escalation.Module", "SentinelLiveMonitor.Module", "KoreSentinel.Module", "SentinelWebApi"]),
        E("OMEGA-27", "OmegaWorkflow", OmegaTier.Omega30,
            "Universal Workflow Fabric and Marketplace — durable executable workflows",
            "OMEGA-27", ["runbooks", "KoreOps.Module"]),
        E("OMEGA-28", "OmegaIdentity", OmegaTier.Omega30,
            "Entra federation, KoreID, Sovereign Passport and granular access",
            "OMEGA-28", ["KoreID.Module", "KorePassport.Module", "KoreNet.Auth", "koreid-portal"]),
        E("OMEGA-29", "OmegaBusiness", OmegaTier.Omega30,
            "ERP, CRM, Business Suite, Service Desk and enterprise operations",
            "OMEGA-29", ["KoreCRM.Module", "UBI.Module", "Healthcare.Module", "AFRA.Module"]),
        E("OMEGA-30", "OmegaCertification", OmegaTier.Omega30,
            "Academy, competency, entitlement and production certification",
            "OMEGA-30", ["certification", "KoreNation.Genesis"]),

        // ---------- Tier Omega-40 (§1, entries 31–40) ----------
        E("OMEGA-31", "OmegaTruth", OmegaTier.Omega40,
            "Ledger-Truth Mesh and authoritative evidence provenance",
            "OMEGA-31", ["KoreNet.OmegaEngine/TruthMesh", "KoreVeritas.Module"]),
        E("OMEGA-32", "OmegaRipples", OmegaTier.Omega40,
            "Durable event propagation — publication, routing, acknowledgment, dead-letter",
            "OMEGA-32", ["AzureEventGrid.Integration.Module", "SignalR.Integration.Module", "Common.Fabric"]),
        E("OMEGA-33", "OmegaHarmonics", OmegaTier.Omega40,
            "Cross-system consistency and reconciliation intelligence",
            "OMEGA-33", ["KoreNet.OmegaEngine/Harmonic"]),
        E("OMEGA-34", "OmegaMerge", OmegaTier.Omega40,
            "Ledger Merge Sync and controlled convergence",
            "OMEGA-34", ["KoreReconcile.Module", "KoreReconcile.Core", "KoreReconcile.Services", "KoreNet.Data.Reconciler"],
            ["OMEGALEDGER"]),
        E("OMEGA-35", "OmegaBankFactory", OmegaTier.Omega40,
            "Autonomous Bank Integration Factory under institutional authorization",
            "OMEGA-35", ["BankOnboarding.Module", "UniversalOnboarding.Module", "GBCC.PerBankAutomation.Module"]),
        E("OMEGA-36", "OmegaNodes", OmegaTier.Omega40,
            "RTNs, agent nodes, observer nodes, edge nodes and Supernodes",
            "OMEGA-36", ["NodeManagement.Module", "Rtn.Module", "KoreChain.Validators", "SatelliteMesh.Module"]),
        E("OMEGA-37", "OmegaControl", OmegaTier.Omega40,
            "Master, Universal, Institutional and Edge Control Planes",
            "OMEGA-37", ["ToggleManagement.Module", "GeneralBenjii.CommandCenter.Module", "AdminPortal", "portals"]),
        E("OMEGA-38", "OmegaConfig", OmegaTier.Omega40,
            "Settings, ConfigMaps, toggles and Desired State Manifests",
            "OMEGA-38", ["KoreNet.Config", "ToggleManagement.Module", "fabric-config", "manifests"]),
        E("OMEGA-39", "OmegaDeploy", OmegaTier.Omega40,
            "Releases, deployment management, recovery and rollback",
            "OMEGA-39", ["deploy", "k8s", "k8s-deploy", "release", "Infrastructure", "KORS.GoLive.Module"]),
        E("OMEGA-40", "OmegaStress", OmegaTier.Omega40,
            "Ecosystem Stress Test Lab, resilience engineering and release validation",
            "OMEGA-40", ["KorePerformance.Benchmarking", "KorePerformance.Monitoring", ".github/agents/ananzi.agent.md"]),

        // ---------- Tier Omega-50 (§1, entries 41–50) ----------
        E("OMEGA-41", "OmegaDigitalTwin", OmegaTier.Omega50,
            "Ecosystem topology, simulation and operational modelling",
            "OMEGA-41", ["KoreNet.OmegaEngine/Twins", "KoreNet.Topology"]),
        E("OMEGA-42", "OmegaCausality", OmegaTier.Omega50,
            "Explainable root-cause and dependency analysis",
            "OMEGA-42", ["KoreNet.OmegaEngine/Cascades", "PaymentDiagnostics.Module"]),
        E("OMEGA-43", "OmegaPredict", OmegaTier.Omega50,
            "Forecasting, predictive operations and early-warning intelligence",
            "OMEGA-43", [".github/agents/the-oracle.agent.md", ".github/agents/livinci.agent.md", ".github/agents/livinci-codex.agent.md"]),
        E("OMEGA-44", "OmegaFinality", OmegaTier.Omega50,
            "Evidence-dependent financial and operational finality",
            "OMEGA-44", ["PaymentFinality.Module", "Sentinel.LedgerFinality"],
            ["OMEGASETTLEMENT"]),
        E("OMEGA-45", "OmegaRecovery", OmegaTier.Omega50,
            "Controlled repair, resilience, rollback and recovery",
            "OMEGA-45", ["Sentinel.ForceClear.Engine", "Sentinel.ForceClear.Service", "runbooks", "remediation"]),
        E("OMEGA-46", "OmegaCommerce", OmegaTier.Omega50,
            "Product, service, API, integration and workflow marketplaces",
            "OMEGA-46", ["KoreExchange.Module", "KoreDex.Module", "TokenLaunch.Module", "registries"]),
        E("OMEGA-47", "OmegaAcademy", OmegaTier.Omega50,
            "Enterprise training, practical labs, skills and certification",
            "OMEGA-47", ["PersonaTraining"]),
        E("OMEGA-48", "OmegaAudit", OmegaTier.Omega50,
            "Continuous audit, lineage, evidence and MQSGA integration",
            "OMEGA-48", ["KoreNet.OmegaEngine/Mqsga", "KoreAudit.Module", "InspectorGadget.Module", "audit_packs"]),
        E("OMEGA-49", "OmegaSynchrony", OmegaTier.Omega50,
            "CRM, Service Desk, Operations and cross-domain state coordination",
            "OMEGA-49", ["KoreMesh.Module", "MSTeamsNotification.Module", "Teams.Integration.Module"]),
        E("OMEGA-50", "OmegaEvolution", OmegaTier.Omega50,
            "Controlled capability discovery, upgrade and continuous engineering",
            "OMEGA-50"),

        // ---------- Advanced register (§4, separate from the OMEGA-50 tier) ----------
        E("OMEGA-A01", "OmegaCelestial", OmegaTier.Advanced,
            "§4 advanced: global infrastructure coordination, jurisdictional mapping, capacity analysis",
            "OMEGA-A01"),
        E("OMEGA-A02", "OmegaTranscendental", OmegaTier.Advanced,
            "§4 advanced: symbolic reasoning, knowledge synthesis, cross-domain optimization",
            "OMEGA-A02"),
        E("OMEGA-A03", "OmegaAbsolute", OmegaTier.Advanced,
            "§4: comprehensive policy consistency and invariant enforcement — bounded, never unlimited authority",
            "OMEGA-A03", ["KoreNet.Governance", "policy"]),
        E("OMEGA-A04", "OmegaOmniVision", OmegaTier.Advanced,
            "§4: unified permission-aware visibility across the ecosystem",
            "OMEGA-A04", ["OmniView", "OmniView.Module", "KoreNet.SAPaymentVisibility.Module"]),
        E("OMEGA-A05", "OmegaResonance", OmegaTier.Advanced,
            "§4: cross-domain signal correlation and propagation integrity",
            "OMEGA-A05"),
        E("OMEGA-A06", "OmegaHorizon", OmegaTier.Advanced,
            "§4: strategic forecasting, emerging risks, capacity planning, future capability discovery",
            "OMEGA-A06", ["KoreOracle.Module", "AzureAIFoundry.Module", ".github/agents/the-oracle.agent.md"]),
        E("OMEGA-A07", "OmegaSingularity", OmegaTier.Advanced,
            "§4: unified intelligence coordination — explainable, bounded autonomy",
            "OMEGA-A07"),
        E("OMEGA-A08", "OmegaSovereign", OmegaTier.Advanced,
            "§4: institutional jurisdiction, delegated authority, sovereign constraints, cross-border policy",
            "OMEGA-A08", ["KoreNet.Sovereign.Core", "SovereignDomains.Module", "SovereignGlobal.Module"]),
        E("OMEGA-A09", "OmegaRegenesis", OmegaTier.Advanced,
            "§4: controlled reinitialization, rebuild and restoration preserving financial history and authority",
            "OMEGA-A09", ["remediation", "runbooks"]),
        E("OMEGA-A10", "OmegaEternal", OmegaTier.Advanced,
            "§4: long-term continuity, disaster recovery, retention, institutional succession",
            "OMEGA-A10"),
        E("OMEGA-A11", "OmegaMetamorphosis", OmegaTier.Advanced,
            "§4: controlled modernization of obsolete implementations without losing function or lineage",
            "OMEGA-A11"),
        E("OMEGA-A12", "OmegaCoherence", OmegaTier.Advanced,
            "§4: cross-domain configuration, data-contract and workflow consistency verification",
            "OMEGA-A12"),
        E("OMEGA-A13", "OmegaVanguard", OmegaTier.Advanced,
            "§4: proactive security, resilience and operational risk discovery via Sentinel and MQSGA",
            "OMEGA-A13", ["Sentinel.Module", "KoreNet.OmegaEngine/Mqsga"]),
        E("OMEGA-A14", "OmegaQuorum", OmegaTier.Advanced,
            "§4: governance and approval assurance — signers, quorum rules, delegation verification",
            "OMEGA-A14", ["KoreApprovals.Module", "KoreNet.Governance"]),
        E("OMEGA-A15", "OmegaOmega", OmegaTier.Advanced,
            "§3: master end-state evaluation, lifecycle closure and convergence management",
            "OMEGA-A15", ["KoreNet.OmegaEngine/EndState/OmegaOmegaEvaluator.cs"]),
        E("OMEGA-A16", "OmegaInfinity", OmegaTier.Advanced,
            "§2: continuous capability lifecycle and controlled evolution framework",
            "OMEGA-A16"),
        E("OMEGA-A17", "OmegaInfinityPrime", OmegaTier.Advanced,
            "Approval- and evidence-gated advancement of the capability lifecycle",
            "OMEGA-A17", dependencies: ["OMEGA-04", "OMEGA-A16"]),
    ];

    private static OmegaCatalogueEntry E(
        string id, string name, OmegaTier tier, string scope,
        string? implementedBy = null,
        string[]? discovered = null,
        string[]? dependencies = null) =>
        new(id, name, tier, scope, implementedBy, discovered ?? [], dependencies ?? []);
}
