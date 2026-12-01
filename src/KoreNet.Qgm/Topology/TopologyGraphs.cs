using System.Collections.Concurrent;
using KoreNet.Qgm.Domain;

namespace KoreNet.Qgm.Topology;

/// <summary>
/// Spec §17–§21 — one temporal topology graph per plane. Nodes and edges carry
/// bitemporal validity; edges only connect nodes within the plane. Cross-plane
/// correlation happens in <see cref="QgmEntanglementMap"/> via KoreIDs.
/// Deliberately does not store precise personal location data (§17).
/// </summary>
public class TopologyGraph
{
    private readonly ConcurrentDictionary<string, TopologyNode> _nodes = new();
    private readonly ConcurrentDictionary<string, TopologyEdge> _edges = new();

    public TopologyPlane Plane { get; }

    protected TopologyGraph(TopologyPlane plane) => Plane = plane;

    public void UpsertNode(TopologyNode node)
    {
        if (node.Plane != Plane)
            throw new InvalidOperationException($"Node plane {node.Plane} does not belong to {Plane} graph");
        _nodes[node.NodeId] = node;
    }

    public void UpsertEdge(TopologyEdge edge)
    {
        if (edge.Plane != Plane)
            throw new InvalidOperationException($"Edge plane {edge.Plane} does not belong to {Plane} graph");
        if (!_nodes.ContainsKey(edge.FromNodeId) || !_nodes.ContainsKey(edge.ToNodeId))
            throw new InvalidOperationException("Edge endpoints must exist in the graph — fail closed");
        _edges[edge.EdgeId] = edge;
    }

    public TopologyNode? GetNode(string nodeId) => _nodes.TryGetValue(nodeId, out var n) ? n : null;
    public TopologyNode? GetNodeByKoreId(string koreId)
        => _nodes.Values.FirstOrDefault(n => n.KoreId == koreId);

    public IReadOnlyList<TopologyNode> Nodes => _nodes.Values.ToArray();
    public IReadOnlyList<TopologyEdge> Edges => _edges.Values.ToArray();

    /// <summary>Effective (currently valid) edges from a node.</summary>
    public IReadOnlyList<TopologyEdge> EdgesFrom(string nodeId, DateTimeOffset? at = null)
    {
        var t = at ?? DateTimeOffset.UtcNow;
        return _edges.Values
            .Where(e => e.FromNodeId == nodeId && e.Validity.IsEffective(t))
            .ToArray();
    }

    /// <summary>BFS path between two nodes over currently effective edges. Empty if none.</summary>
    public IReadOnlyList<string> Path(string fromNodeId, string toNodeId)
    {
        if (!_nodes.ContainsKey(fromNodeId) || !_nodes.ContainsKey(toNodeId))
            return Array.Empty<string>();
        var visited = new Dictionary<string, string?> { [fromNodeId] = null };
        var queue = new Queue<string>();
        queue.Enqueue(fromNodeId);
        while (queue.Count > 0)
        {
            var cur = queue.Dequeue();
            if (cur == toNodeId) break;
            foreach (var e in EdgesFrom(cur))
                if (!visited.ContainsKey(e.ToNodeId))
                {
                    visited[e.ToNodeId] = cur;
                    queue.Enqueue(e.ToNodeId);
                }
        }
        if (!visited.ContainsKey(toNodeId))
            return Array.Empty<string>();
        var path = new List<string>();
        for (string? cur = toNodeId; cur is not null; cur = visited[cur])
            path.Insert(0, cur);
        return path;
    }
}

/// <summary>Spec §17 — physical/infrastructure plane.</summary>
public sealed class PhysicalTopologyGraph : TopologyGraph
{
    public PhysicalTopologyGraph() : base(TopologyPlane.Physical) { }
}

/// <summary>Spec §18 — logical transport plane.</summary>
public sealed class LogicalTopologyGraph : TopologyGraph
{
    public LogicalTopologyGraph() : base(TopologyPlane.Logical) { }
}

/// <summary>Spec §19 — trust plane: anchors, mandates, delegations, certificates.</summary>
public sealed class TrustTopologyGraph : TopologyGraph
{
    public TrustTopologyGraph() : base(TopologyPlane.Trust) { }
}

/// <summary>Spec §20 — monetary plane: accounts, ledgers, rails, custody, settlement pathways.</summary>
public sealed class MonetaryTopologyGraph : TopologyGraph
{
    public MonetaryTopologyGraph() : base(TopologyPlane.Monetary) { }
}
