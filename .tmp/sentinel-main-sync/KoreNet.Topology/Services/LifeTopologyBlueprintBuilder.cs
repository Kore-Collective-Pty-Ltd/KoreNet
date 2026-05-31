using System.Reflection;
using System.Text.Json;
using KoreNet.Topology.Models;

namespace KoreNet.Topology.Services;

/// <summary>
/// Loads the canonical L.I.F.E. sovereign platform blueprint from an embedded configuration document.
/// This keeps the production control-plane definition declarative and auditable rather than encoded as imperative C#.
/// </summary>
public static class LifeTopologyBlueprintBuilder
{
    private static readonly Lazy<TopologyGraph> CachedGraph = new(LoadBlueprint, isThreadSafe: true);

    public static TopologyGraph Build() => CloneGraph(CachedGraph.Value);

    private static TopologyGraph LoadBlueprint()
    {
        var assembly = Assembly.GetExecutingAssembly();
        var resourceName = assembly
            .GetManifestResourceNames()
            .Single(name => name.EndsWith("life-topology.blueprint.json", StringComparison.OrdinalIgnoreCase));

        using var stream = assembly.GetManifestResourceStream(resourceName)
            ?? throw new InvalidOperationException($"Embedded L.I.F.E. blueprint resource '{resourceName}' was not found.");
        using var reader = new StreamReader(stream);

        var json = reader.ReadToEnd();
        var document = JsonSerializer.Deserialize<BlueprintDocument>(json, JsonOptions)
            ?? throw new InvalidOperationException("Embedded L.I.F.E. blueprint document could not be deserialized.");

        var graph = new TopologyGraph
        {
            GeneratedBy = string.IsNullOrWhiteSpace(document.GeneratedBy)
                ? "KoreNet.Topology.LifeTopologyBlueprintBuilder"
                : document.GeneratedBy,
            Metadata = document.Metadata.ToDictionary(pair => pair.Key, pair => pair.Value, StringComparer.OrdinalIgnoreCase)
        };

        graph.Nodes.AddRange(document.Nodes.Select(node => new TopologyNode
        {
            Id = node.Id,
            Name = node.Name,
            NodeType = Enum.Parse<TopologyNodeType>(node.NodeType, ignoreCase: true),
            ParentId = node.ParentId,
            Currency = node.Currency,
            Status = string.IsNullOrWhiteSpace(node.Status) ? "Blueprint" : node.Status,
            Properties = node.Properties.ToDictionary(pair => pair.Key, pair => pair.Value, StringComparer.OrdinalIgnoreCase)
        }));

        graph.Edges.AddRange(document.Edges.Select(edge => new TopologyEdge
        {
            Id = edge.Id,
            SourceNodeId = edge.SourceNodeId,
            TargetNodeId = edge.TargetNodeId,
            EdgeType = Enum.Parse<TopologyEdgeType>(edge.EdgeType, ignoreCase: true),
            Label = edge.Label,
            Properties = edge.Properties.ToDictionary(pair => pair.Key, pair => pair.Value, StringComparer.OrdinalIgnoreCase)
        }));

        return graph;
    }

    private static TopologyGraph CloneGraph(TopologyGraph source)
    {
        var graph = new TopologyGraph
        {
            GeneratedBy = source.GeneratedBy,
            Metadata = source.Metadata.ToDictionary(pair => pair.Key, pair => pair.Value, StringComparer.OrdinalIgnoreCase)
        };

        graph.Nodes.AddRange(source.Nodes.Select(node => new TopologyNode
        {
            Id = node.Id,
            Name = node.Name,
            NodeType = node.NodeType,
            ParentId = node.ParentId,
            Currency = node.Currency,
            Status = node.Status,
            Properties = node.Properties.ToDictionary(pair => pair.Key, pair => pair.Value, StringComparer.OrdinalIgnoreCase)
        }));

        graph.Edges.AddRange(source.Edges.Select(edge => new TopologyEdge
        {
            Id = edge.Id,
            SourceNodeId = edge.SourceNodeId,
            TargetNodeId = edge.TargetNodeId,
            EdgeType = edge.EdgeType,
            Label = edge.Label,
            Properties = edge.Properties.ToDictionary(pair => pair.Key, pair => pair.Value, StringComparer.OrdinalIgnoreCase)
        }));

        return graph;
    }

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        ReadCommentHandling = JsonCommentHandling.Skip,
        AllowTrailingCommas = true
    };

    private sealed record BlueprintDocument
    {
        public string? GeneratedBy { get; init; }
        public Dictionary<string, string> Metadata { get; init; } = new(StringComparer.OrdinalIgnoreCase);
        public List<BlueprintNode> Nodes { get; init; } = [];
        public List<BlueprintEdge> Edges { get; init; } = [];
    }

    private sealed record BlueprintNode
    {
        public required string Id { get; init; }
        public required string Name { get; init; }
        public required string NodeType { get; init; }
        public string? ParentId { get; init; }
        public string? Currency { get; init; }
        public string? Status { get; init; }
        public Dictionary<string, string> Properties { get; init; } = new(StringComparer.OrdinalIgnoreCase);
    }

    private sealed record BlueprintEdge
    {
        public required string Id { get; init; }
        public required string SourceNodeId { get; init; }
        public required string TargetNodeId { get; init; }
        public required string EdgeType { get; init; }
        public string? Label { get; init; }
        public Dictionary<string, string> Properties { get; init; } = new(StringComparer.OrdinalIgnoreCase);
    }
}