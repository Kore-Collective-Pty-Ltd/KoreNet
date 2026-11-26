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

/// <summary>Result of loading the snapshot; fails closed with a reason, never a default.</summary>
public sealed record SuperNodeSnapshotResult(SuperNodeCommandCenterSnapshot? Snapshot, string? Error)
{
    public bool Available => Snapshot is not null;
}
