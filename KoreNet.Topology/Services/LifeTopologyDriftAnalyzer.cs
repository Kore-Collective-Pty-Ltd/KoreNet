using KoreNet.Topology.Models;

namespace KoreNet.Topology.Services;

/// <summary>
/// Compares the canonical L.I.F.E. blueprint against the portions of runtime topology that
/// the PostgreSQL-backed discovery service can actually observe.
/// </summary>
public static class LifeTopologyDriftAnalyzer
{
    private static readonly TopologyNodeType[] ObservableNodeTypes =
    [
        TopologyNodeType.Vault,
        TopologyNodeType.Account,
        TopologyNodeType.Corridor,
        TopologyNodeType.Ledger,
        TopologyNodeType.Wallet,
        TopologyNodeType.Connector,
        TopologyNodeType.TreasuryNode,
        TopologyNodeType.LiquidityPool,
        TopologyNodeType.ApprovalGate
    ];

    public static LifeTopologyDriftReport Analyze(TopologyGraph blueprint, TopologyGraph live)
    {
        var liveCounts = ObservableNodeTypes.ToDictionary(
            nodeType => nodeType.ToString(),
            nodeType => live.Nodes.Count(node => node.NodeType == nodeType));

        var missingObservableTypes = liveCounts
            .Where(pair => pair.Value == 0)
            .Select(pair => pair.Key)
            .ToList();

        var observableTypeCoverage = ObservableNodeTypes.Length == 0
            ? 100.0
            : Math.Round((ObservableNodeTypes.Length - missingObservableTypes.Count) * 100.0 / ObservableNodeTypes.Length, 1);

        var blueprintOnlyNodeCount = blueprint.Nodes.Count(node => node.NodeType is TopologyNodeType.Lane
            or TopologyNodeType.Service
            or TopologyNodeType.Institution
            or TopologyNodeType.ExternalInstitution
            or TopologyNodeType.DataStore);

        var driftSeverity = missingObservableTypes.Count switch
        {
            0 => "nominal",
            <= 2 => "watch",
            <= 4 => "degraded",
            _ => "critical"
        };

        return new LifeTopologyDriftReport
        {
            BlueprintNodeCount = blueprint.Nodes.Count,
            BlueprintEdgeCount = blueprint.Edges.Count,
            LiveNodeCount = live.Nodes.Count,
            LiveEdgeCount = live.Edges.Count,
            ObservableTypeCoverage = observableTypeCoverage,
            DriftSeverity = driftSeverity,
            MissingObservableTypes = missingObservableTypes,
            LiveNodeTypeCounts = liveCounts,
            BlueprintOnlyNodeCount = blueprintOnlyNodeCount,
            Notes =
            [
                "Drift comparison is limited to topology categories observable via PostgreSQL-backed discovery.",
                "Service, lane, institution, and Azure placement nodes in the blueprint are authoritative design intent, not direct database discoveries.",
                "A missing observable type indicates runtime topology discovery could not find any node in that category."
            ]
        };
    }
}

public sealed record LifeTopologyDriftReport
{
    public int BlueprintNodeCount { get; init; }
    public int BlueprintEdgeCount { get; init; }
    public int LiveNodeCount { get; init; }
    public int LiveEdgeCount { get; init; }
    public double ObservableTypeCoverage { get; init; }
    public string DriftSeverity { get; init; } = "unknown";
    public IReadOnlyList<string> MissingObservableTypes { get; init; } = [];
    public IReadOnlyDictionary<string, int> LiveNodeTypeCounts { get; init; } = new Dictionary<string, int>();
    public int BlueprintOnlyNodeCount { get; init; }
    public IReadOnlyList<string> Notes { get; init; } = [];
}