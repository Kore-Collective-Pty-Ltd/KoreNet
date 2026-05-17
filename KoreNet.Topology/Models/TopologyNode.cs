namespace KoreNet.Topology.Models;

/// <summary>
/// Represents a node in the KoreNet financial topology graph.
/// </summary>
public sealed class TopologyNode
{
    public string Id { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public TopologyNodeType NodeType { get; set; }
    public string? ParentId { get; set; }
    public string? Currency { get; set; }
    public string? Status { get; set; }
    public Dictionary<string, string> Properties { get; set; } = new();
    public DateTimeOffset DiscoveredAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Represents an edge (relationship) in the KoreNet financial topology graph.
/// </summary>
public sealed class TopologyEdge
{
    public string Id { get; set; } = string.Empty;
    public string SourceNodeId { get; set; } = string.Empty;
    public string TargetNodeId { get; set; } = string.Empty;
    public TopologyEdgeType EdgeType { get; set; }
    public string? Label { get; set; }
    public Dictionary<string, string> Properties { get; set; } = new();
    public DateTimeOffset DiscoveredAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// The complete topology graph.
/// </summary>
public sealed class TopologyGraph
{
    public List<TopologyNode> Nodes { get; set; } = new();
    public List<TopologyEdge> Edges { get; set; } = new();
    public Dictionary<string, string> Metadata { get; set; } = new();
    public DateTimeOffset GeneratedAtUtc { get; set; } = DateTimeOffset.UtcNow;
    public string GeneratedBy { get; set; } = "KoreNet.Topology";
}

public enum TopologyNodeType
{
    Lane,
    Bank,
    Vault,
    Account,
    Wallet,
    Ledger,
    Institution,
    ExternalInstitution,
    DataStore,
    TreasuryNode,
    LiquidityPool,
    Connector,
    PaymentRail,
    Corridor,
    Service,
    ApprovalGate,
    SettlementAdapter,
    CorrespondentAccount,
    BlockchainWallet
}

public enum TopologyEdgeType
{
    LaneMembership,
    HostedOn,
    ReadsFrom,
    WritesTo,
    ExecutionFlow,
    InteroperatesWith,
    TreatyEnforcement,
    SettlementRoute,
    CorridorLink,
    VaultPairing,
    LiquidityPath,
    TreasuryMovement,
    DispatchRoute,
    ReleaseDependency,
    GovernanceCheckpoint,
    LedgerRelationship,
    AccountLink,
    WalletBinding
}
