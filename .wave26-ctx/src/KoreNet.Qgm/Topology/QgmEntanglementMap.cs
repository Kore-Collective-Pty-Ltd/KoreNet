using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;

namespace KoreNet.Qgm.Topology;

/// <summary>A cross-plane overlay result for one KoreID (§22).</summary>
public sealed record QgmOverlayResult
{
    public required string KoreId { get; init; }
    public IReadOnlyList<TopologyNode> PhysicalNodes { get; init; } = Array.Empty<TopologyNode>();
    public IReadOnlyList<TopologyNode> LogicalNodes { get; init; } = Array.Empty<TopologyNode>();
    public IReadOnlyList<TopologyNode> TrustNodes { get; init; } = Array.Empty<TopologyNode>();
    public IReadOnlyList<TopologyNode> MonetaryNodes { get; init; } = Array.Empty<TopologyNode>();
    public IReadOnlyList<EntanglementRecord> Entanglements { get; init; } = Array.Empty<EntanglementRecord>();
}

/// <summary>
/// Spec §22 — the graph-of-graphs overlay: PHYSICAL + LOGICAL + TRUST + MONETARY +
/// TEMPORAL + KOREID ENTANGLEMENT. Each plane stays a discrete graph (federated
/// model, §23, §59); the map correlates across planes by KoreID rather than
/// flattening into one database.
/// </summary>
public interface IQgmEntanglementMap
{
    PhysicalTopologyGraph Physical { get; }
    LogicalTopologyGraph Logical { get; }
    TrustTopologyGraph Trust { get; }
    MonetaryTopologyGraph Monetary { get; }
    Task<QgmOverlayResult> OverlayAsync(string koreId, CancellationToken ct = default);
    /// <summary>Spec §39 — verify an observed path against an intended one on a plane.</summary>
    bool PathMatches(TopologyPlane plane, IReadOnlyList<string> intended, IReadOnlyList<string> observed);
}

public sealed class QgmEntanglementMap : IQgmEntanglementMap
{
    private readonly IKoreEntanglementFabric _entanglements;

    public QgmEntanglementMap(
        PhysicalTopologyGraph physical, LogicalTopologyGraph logical,
        TrustTopologyGraph trust, MonetaryTopologyGraph monetary,
        IKoreEntanglementFabric entanglements)
    {
        Physical = physical;
        Logical = logical;
        Trust = trust;
        Monetary = monetary;
        _entanglements = entanglements;
    }

    public PhysicalTopologyGraph Physical { get; }
    public LogicalTopologyGraph Logical { get; }
    public TrustTopologyGraph Trust { get; }
    public MonetaryTopologyGraph Monetary { get; }

    public async Task<QgmOverlayResult> OverlayAsync(string koreId, CancellationToken ct = default)
    {
        var ent = await _entanglements.ForKoreIdAsync(koreId, ct);
        // Correlate: entanglement paths reference node ids on each plane.
        var physicalIds = ent.SelectMany(e => e.PhysicalPath).ToHashSet();
        var logicalIds = ent.SelectMany(e => e.LogicalPath).ToHashSet();
        var trustIds = ent.SelectMany(e => e.TrustPath).ToHashSet();
        var monetaryIds = ent.SelectMany(e => e.MonetaryPath).ToHashSet();

        return new QgmOverlayResult
        {
            KoreId = koreId,
            PhysicalNodes = Physical.Nodes
                .Where(n => n.KoreId == koreId || physicalIds.Contains(n.NodeId)).ToArray(),
            LogicalNodes = Logical.Nodes
                .Where(n => n.KoreId == koreId || logicalIds.Contains(n.NodeId)).ToArray(),
            TrustNodes = Trust.Nodes
                .Where(n => n.KoreId == koreId || trustIds.Contains(n.NodeId)).ToArray(),
            MonetaryNodes = Monetary.Nodes
                .Where(n => n.KoreId == koreId || monetaryIds.Contains(n.NodeId)).ToArray(),
            Entanglements = ent
        };
    }

    public bool PathMatches(TopologyPlane plane, IReadOnlyList<string> intended, IReadOnlyList<string> observed)
    {
        var graph = plane switch
        {
            TopologyPlane.Physical => (TopologyGraph)Physical,
            TopologyPlane.Logical => Logical,
            TopologyPlane.Trust => Trust,
            TopologyPlane.Monetary => Monetary,
            _ => throw new ArgumentOutOfRangeException(nameof(plane))
        };
        // Intended hop sequence must be a contiguous walk of effective edges, and
        // the observed path must equal it node-for-node (§39 anomaly on mismatch).
        for (var i = 0; i + 1 < intended.Count; i++)
            if (graph.Path(intended[i], intended[i + 1]).Count == 0)
                return false;
        return intended.SequenceEqual(observed);
    }
}
