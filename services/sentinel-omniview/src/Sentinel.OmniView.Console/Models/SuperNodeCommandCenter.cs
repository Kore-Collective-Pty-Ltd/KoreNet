namespace Sentinel.OmniView.Console.Models;

/// <summary>
/// Read-only SuperNode Command Center snapshot produced by
/// Scripts/build_supernode_command_center.py from the canonical registry and
/// the Part XXI certification matrix. Schema: korenet.supernode-command-center/v1.
/// </summary>
public sealed class SuperNodeCommandCenterSnapshot
{
    public const string ExpectedSchema = "korenet.supernode-command-center/v1";

    public string Schema { get; set; } = "";
    public string Mode { get; set; } = "";
    public string Generator { get; set; } = "";
    public SuperNodeSnapshotSource Source { get; set; } = new();
    public SuperNodeControls Controls { get; set; } = new();
    public List<string> Dimensions { get; set; } = new();
    public SuperNodeSummary Summary { get; set; } = new();
    public List<Dictionary<string, object>> DimensionCoverage { get; set; } = new();
    public List<SuperNodeView> Nodes { get; set; } = new();
    public List<SuperNodeOwnerBlockers> BlockersByOwner { get; set; } = new();
    public List<SuperNodeApproval> Approvals { get; set; } = new();
    public Dictionary<string, List<string>> Federation { get; set; } = new();
    public OmegaTopology? OmegaTopology { get; set; }
}

public sealed class SuperNodeSnapshotSource
{
    public string Registry { get; set; } = "";
    public string? RegistrySchema { get; set; }
    public string? RegistryVersion { get; set; }
    public string RegistrySha256 { get; set; } = "";
    public string CertificationGenerator { get; set; } = "";
    public string CertificationSchema { get; set; } = "";
    public string? SourceRevision { get; set; }
}

public sealed class SuperNodeControls
{
    public List<string> MutatingControls { get; set; } = new();
    public bool ApprovalsRecordedInConsole { get; set; }
    public string ApprovalPath { get; set; } = "";
    public string? WriteGate { get; set; }
    public string KillSwitch { get; set; } = "";
}

public sealed class SuperNodeSummary
{
    public int Nodes { get; set; }
    public Dictionary<string, int> ByCertification { get; set; } = new();
    public Dictionary<string, int> ByCategory { get; set; } = new();
    public Dictionary<string, int> ByHosting { get; set; } = new();
    public Dictionary<string, int> ByStatus { get; set; } = new();
    public Dictionary<string, int> ByApprovalState { get; set; } = new();
    public int StatusBlockedNodes { get; set; }
    public int NodesWithBlockers { get; set; }
    public int OpenBlockers { get; set; }
    public int BlockerOwners { get; set; }
    public int ExternalIdentitiesVerified { get; set; }
    public int ExternalIdentitiesDeclared { get; set; }
}

public sealed class SuperNodeView
{
    public string Id { get; set; } = "";
    public string DisplayName { get; set; } = "";
    public string Category { get; set; } = "";
    public string Hosting { get; set; } = "";
    public string Status { get; set; } = "";
    public bool StatusBlocked { get; set; }
    public string? Operator { get; set; }
    public string? Host { get; set; }
    public string? Source { get; set; }
    public string? Agent { get; set; }
    public string? FederationGroup { get; set; }
    public string? Bic { get; set; }
    public string? Country { get; set; }
    public SuperNodeExternalIdentity? ExternalIdentity { get; set; }
    public Dictionary<string, string> Capabilities { get; set; } = new();
    public List<SuperNodeEvidence> Evidence { get; set; } = new();
    public List<SuperNodeBlocker> Blockers { get; set; } = new();
    public string Certification { get; set; } = "";
    public List<string> OutstandingDimensions { get; set; } = new();
    public Dictionary<string, string> Dimensions { get; set; } = new();
}

public sealed class SuperNodeExternalIdentity
{
    public bool Verified { get; set; }
    public int Level { get; set; }
}

public sealed class SuperNodeEvidence
{
    public string? Kind { get; set; }
    public string? Authority { get; set; }
    public string? Result { get; set; }
    public string? Ref { get; set; }
}

public sealed class SuperNodeBlocker
{
    public string Owner { get; set; } = "";
    public string Requirement { get; set; } = "";
}

public sealed class SuperNodeOwnerBlockers
{
    public string Owner { get; set; } = "";
    public int Count { get; set; }
    public List<SuperNodeOwnerBlockerItem> Items { get; set; } = new();
}

public sealed class SuperNodeOwnerBlockerItem
{
    public string Node { get; set; } = "";
    public string Requirement { get; set; } = "";
}

public sealed class SuperNodeApproval
{
    public string Node { get; set; } = "";
    public string DisplayName { get; set; } = "";
    public string State { get; set; } = "";
    public List<SuperNodeOutstandingApproval> OutstandingApprovals { get; set; } = new();
    public List<string> UpstreamDimensions { get; set; } = new();
    public int OpenBlockers { get; set; }
}

public sealed class SuperNodeOutstandingApproval
{
    public string Dimension { get; set; } = "";
    public string EvidenceKind { get; set; } = "";
    public List<string> AcceptedAuthorities { get; set; } = new();
}

public sealed class OmegaTopology
{
    public const string ExpectedSchema = "korenet.omega-topology/v1";

    public string Schema { get; set; } = "";
    public string EvidenceMode { get; set; } = "";
    public string RuntimeAssertion { get; set; } = "";
    public OmegaGenesisTopology GenesisBlock07 { get; set; } = new();
    public List<OmegaSuperPlane> SuperPlanes { get; set; } = new();
    public OmegaNodeDeskTopology NodeDesk { get; set; } = new();
    public OmegaKutgTopology Kutg { get; set; } = new();
    public OmegaSettlementConnectorTopology SettlementConnectors { get; set; } = new();
}

public sealed class OmegaGenesisTopology
{
    public string EvidenceState { get; set; } = "";
    public bool ModuleSourcePresent { get; set; }
    public string ModuleSource { get; set; } = "";
    public string AuthoritySource { get; set; } = "";
    public string? AuthorityId { get; set; }
    public string? Mode { get; set; }
    public string ExecutionStage { get; set; } = "";
    public OmegaGenesisAnchor Genesis { get; set; } = new();
    public OmegaUniversalSettlementAnchor UniversalSettlement { get; set; } = new();
}

public sealed class OmegaGenesisAnchor
{
    public string? Role { get; set; }
    public string? Authority { get; set; }
    public bool CanFinalise { get; set; }
    public string? Chain { get; set; }
}

public sealed class OmegaUniversalSettlementAnchor
{
    public string? Role { get; set; }
    public string? Authority { get; set; }
    public bool CanFinalise { get; set; }
    public int FinalisationGateCount { get; set; }
}

public sealed class OmegaSuperPlane
{
    public string Id { get; set; } = "";
    public string DisplayName { get; set; } = "";
    public string EvidenceState { get; set; } = "";
    public string MappingRule { get; set; } = "";
    public int NodeCount { get; set; }
    public List<string> Nodes { get; set; } = new();
    public Dictionary<string, int> ByStatus { get; set; } = new();
    public Dictionary<string, int> ByCertification { get; set; } = new();
    public int BlockedNodes { get; set; }
    public int OpenBlockers { get; set; }
}

public sealed class OmegaNodeDeskTopology
{
    public string Runbook { get; set; } = "";
    public string? RunbookId { get; set; }
    public string DeclaredStatus { get; set; } = "";
    public string EvidenceState { get; set; } = "";
    public int DeskCount { get; set; }
    public int ClusterCount { get; set; }
    public int RegionCount { get; set; }
    public Dictionary<string, int> ByRegion { get; set; } = new();
    public List<OmegaNodeDeskRow> Desks { get; set; } = new();
    public OmegaUsettLTopology Usettl { get; set; } = new();
    public OmegaNodeDeskContract Contract { get; set; } = new();
}

public sealed class OmegaNodeDeskRow
{
    public string? Bic { get; set; }
    public string? BankSlug { get; set; }
    public string? Deployment { get; set; }
    public string? Namespace { get; set; }
    public string? Cluster { get; set; }
    public string? Region { get; set; }
    public string EvidenceState { get; set; } = "";
}

public sealed class OmegaUsettLTopology
{
    public int MemberCount { get; set; }
    public string? MemberSource { get; set; }
    public int PairingManifestCount { get; set; }
}

public sealed class OmegaNodeDeskContract
{
    public bool? MovesMoney { get; set; }
    public bool? SubmitsBankInstructions { get; set; }
    public bool? MutatesBalances { get; set; }
    public bool? ShadowModeOnly { get; set; }
    public bool? FailClosed { get; set; }
}

public sealed class OmegaKutgTopology
{
    public string EvidenceState { get; set; } = "";
    public OmegaCanonicalIdentity CanonicalIdentity { get; set; } = new();
    public OmegaFinalityTopology Finality { get; set; } = new();
    public OmegaSettlementStateMachineTopology SettlementStateMachine { get; set; } = new();
    public OmegaIso20022Topology Iso20022 { get; set; } = new();
    public OmegaNodeDeskVerification NodeDeskVerification { get; set; } = new();
}

public sealed class OmegaCanonicalIdentity
{
    public string Source { get; set; } = "";
    public bool SourcePresent { get; set; }
    public List<string> AliasFields { get; set; } = new();
    public int AliasCount { get; set; }
    public string DuplicateAliasPolicy { get; set; } = "";
}

public sealed class OmegaFinalityTopology
{
    public string Source { get; set; } = "";
    public bool SourcePresent { get; set; }
    public List<string> States { get; set; } = new();
    public int StateCount { get; set; }
    public string? TerminalState { get; set; }
    public List<string> EvidenceClasses { get; set; } = new();
    public List<string> ExternalEvidenceClasses { get; set; } = new();
    public bool InternalEvidenceNeverFinal { get; set; }
}

public sealed class OmegaSettlementStateMachineTopology
{
    public string ModelSource { get; set; } = "";
    public string ServiceSource { get; set; } = "";
    public bool SourcePresent { get; set; }
    public List<string> States { get; set; } = new();
    public int StateCount { get; set; }
    public List<string> TerminalStates { get; set; } = new();
    public bool EmitsSettlementCreated { get; set; }
    public bool EmitsSettlementStateChanged { get; set; }
    public bool InvalidTransitionRejected { get; set; }
}

public sealed class OmegaIso20022Topology
{
    public List<string> ModulePaths { get; set; } = new();
    public int ModulePathCount { get; set; }
}

public sealed class OmegaNodeDeskVerification
{
    public string Source { get; set; } = "";
    public bool SourcePresent { get; set; }
}

public sealed class OmegaSettlementConnectorTopology
{
    public string EvidenceState { get; set; } = "";
    public OmegaSettlementAuthority Authority { get; set; } = new();
    public OmegaBankInstallExamples BankInstallExamples { get; set; } = new();
    public OmegaUniversalSettlementConfig UniversalSettlementConfig { get; set; } = new();
    public OmegaSettlementRails Rails { get; set; } = new();
}

public sealed class OmegaSettlementAuthority
{
    public string Source { get; set; } = "";
    public string? AuthorityId { get; set; }
    public string ExecutionStage { get; set; } = "";
    public string? Mode { get; set; }
    public string? DefaultBankLegacyAuthority { get; set; }
    public int EvidencedBankCount { get; set; }
    public int DeclaredBankCount { get; set; }
    public bool CanFinalise { get; set; }
}

public sealed class OmegaBankInstallExamples
{
    public int Count { get; set; }
    public Dictionary<string, int> ByCountry { get; set; } = new();
    public Dictionary<string, int> ByPostingMode { get; set; } = new();
    public List<OmegaBankConnector> Connectors { get; set; } = new();
}

public sealed class OmegaBankConnector
{
    public string? BankCode { get; set; }
    public string? BankName { get; set; }
    public string? SwiftCode { get; set; }
    public string? Country { get; set; }
    public string PostingMode { get; set; } = "";
    public string SettlementType { get; set; } = "";
    public List<string> Capabilities { get; set; } = new();
    public string Source { get; set; } = "";
    public string VerificationState { get; set; } = "";
}

public sealed class OmegaUniversalSettlementConfig
{
    public string Source { get; set; } = "";
    public int CountryCount { get; set; }
    public int BankCount { get; set; }
    public Dictionary<string, int> ByPostingMode { get; set; } = new();
    public List<OmegaUniversalSettlementBank> Banks { get; set; } = new();
}

public sealed class OmegaUniversalSettlementBank
{
    public string? Country { get; set; }
    public string? BankCode { get; set; }
    public string? SwiftCode { get; set; }
    public string PostingMode { get; set; } = "";
    public string SettlementType { get; set; } = "";
}

public sealed class OmegaSettlementRails
{
    public OmegaQuantRail Quant { get; set; } = new();
    public OmegaRailEvidence Usettl { get; set; } = new();
    public OmegaRailEvidence TokenizedDeposits { get; set; } = new();
    public OmegaRailEvidence EligibleDigitalAssets { get; set; } = new();
}

public sealed class OmegaQuantRail
{
    public string? Source { get; set; }
    public string? AdapterSource { get; set; }
    public string Status { get; set; } = "";
    public bool Enabled { get; set; }
    public string ExecutionAuthority { get; set; } = "";
    public bool MovesMoney { get; set; }
    public string? FeatureFlag { get; set; }
    public string EvidenceState { get; set; } = "";
}

public sealed class OmegaRailEvidence
{
    public string? MemberCountEvidence { get; set; }
    public string EvidenceState { get; set; } = "";
}

/// <summary>Result of loading the snapshot; fails closed with a reason, never a default.</summary>
public sealed record SuperNodeSnapshotResult(SuperNodeCommandCenterSnapshot? Snapshot, string? Error)
{
    public bool Available => Snapshot is not null;
}
