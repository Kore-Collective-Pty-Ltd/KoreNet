using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Relationship Graph engine (§20) — pure, deterministic, no persistence.
/// Owns the authoritative edge-type vocabulary, edge validation, and
/// subgraph extraction used by the §62 KoreNation hierarchy view.
/// Implements IScopedService so the fleet self-registration scan wires it
/// into DI without a Program.cs edit (it is stateless — scoped is safe).
/// </summary>
public class RelationshipGraphEngine : IScopedService
{
    /// <summary>§20 authoritative edge types.</summary>
    public static readonly IReadOnlySet<string> AllowedEdgeTypes =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "OWNS", "CONTROLS", "MANAGES", "REGULATES", "BANKS", "FUNDS",
            "OPERATES", "SERVICES", "GUARANTEES", "REPORTS_TO", "MEMBER_OF"
        };

    /// <summary>
    /// Edges where the FROM party stands above the TO party in the §62
    /// hierarchy (ownership / authority / control / regulation / funding).
    /// </summary>
    public static readonly IReadOnlySet<string> AuthorityEdgeTypes =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        { "OWNS", "CONTROLS", "MANAGES", "REGULATES", "OPERATES", "GUARANTEES", "FUNDS" };

    /// <summary>
    /// Edges where the FROM party stands below the TO party
    /// (user REPORTS_TO entity, entity MEMBER_OF bank…).
    /// </summary>
    public static readonly IReadOnlySet<string> ReverseAuthorityEdgeTypes =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        { "REPORTS_TO", "MEMBER_OF" };

    /// <summary>
    /// Denormalized edge view consumed by <see cref="BuildSubgraph"/> —
    /// the service maps RelationshipEdgeEntity rows onto this record so the
    /// engine never touches EF types.
    /// </summary>
    public sealed record GraphEdge(
        Guid EdgeId,
        string FromOnboardingId, string FromName, string FromKind,
        string ToOnboardingId, string ToName, string ToKind,
        string EdgeType);

    public static string NormalizeType(string? edgeType)
        => (edgeType ?? string.Empty).Trim().ToUpperInvariant();

    /// <summary>
    /// Validate a proposed edge. Returns a list of errors; empty = valid.
    /// Checks: both endpoints present, no self-loop, edge type in the §20 set.
    /// Endpoint existence is enforced by the service (fail-closed) — the
    /// engine only checks they were supplied.
    /// </summary>
    public List<string> ValidateEdge(string? fromOnboardingId, string? toOnboardingId, string? edgeType)
    {
        var errors = new List<string>();
        if (string.IsNullOrWhiteSpace(fromOnboardingId))
            errors.Add("from onboarding id is required");
        if (string.IsNullOrWhiteSpace(toOnboardingId))
            errors.Add("to onboarding id is required");
        if (string.IsNullOrWhiteSpace(edgeType))
            errors.Add("edge type is required");
        else if (!AllowedEdgeTypes.Contains(NormalizeType(edgeType)))
            errors.Add($"unknown edge type '{edgeType}' — allowed: {string.Join(',', AllowedEdgeTypes.Order())}");
        if (!string.IsNullOrWhiteSpace(fromOnboardingId)
            && !string.IsNullOrWhiteSpace(toOnboardingId)
            && string.Equals(fromOnboardingId.Trim(), toOnboardingId.Trim(), StringComparison.OrdinalIgnoreCase))
            errors.Add("self-loop edges are not permitted");
        return errors;
    }

    /// <summary>
    /// Bounded bidirectional BFS from <paramref name="rootOnboardingId"/> over
    /// the active edge set. Emits the §62 adjacency JSON:
    /// { nodes:[{id,name,kind,onboardingId}], edges:[{from,to,type}] }.
    /// An edge is emitted when both endpoints are within <paramref name="depth"/>
    /// hops of the root, so cross-links inside the frontier are preserved.
    /// </summary>
    public JsonObject BuildSubgraph(
        IReadOnlyList<GraphEdge> edges,
        string rootOnboardingId,
        string rootName,
        string rootKind,
        int depth)
    {
        var hops = Math.Clamp(depth, 1, 8);

        // Bidirectional adjacency — authority flows down, reporting flows up;
        // the view must surface both directions from any root.
        var adjacency = new Dictionary<string, List<GraphEdge>>(StringComparer.OrdinalIgnoreCase);
        foreach (var e in edges)
        {
            if (!adjacency.TryGetValue(e.FromOnboardingId, out var outList))
                adjacency[e.FromOnboardingId] = outList = new List<GraphEdge>();
            if (!adjacency.TryGetValue(e.ToOnboardingId, out var inList))
                adjacency[e.ToOnboardingId] = inList = new List<GraphEdge>();
            outList.Add(e);
            inList.Add(e);
        }

        var dist = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase)
        { [rootOnboardingId] = 0 };
        var queue = new Queue<string>();
        queue.Enqueue(rootOnboardingId);
        while (queue.Count > 0)
        {
            var current = queue.Dequeue();
            var d = dist[current];
            if (d >= hops || !adjacency.TryGetValue(current, out var incident)) continue;
            foreach (var e in incident)
            {
                var next = string.Equals(e.FromOnboardingId, current, StringComparison.OrdinalIgnoreCase)
                    ? e.ToOnboardingId : e.FromOnboardingId;
                if (dist.TryAdd(next, d + 1)) queue.Enqueue(next);
            }
        }

        var nodeInfo = new Dictionary<string, (string Name, string Kind)>(StringComparer.OrdinalIgnoreCase)
        { [rootOnboardingId] = (rootName, rootKind) };
        var edgeJson = new JsonArray();
        foreach (var e in edges)
        {
            if (!dist.ContainsKey(e.FromOnboardingId) || !dist.ContainsKey(e.ToOnboardingId))
                continue;
            nodeInfo.TryAdd(e.FromOnboardingId, (e.FromName, e.FromKind));
            nodeInfo.TryAdd(e.ToOnboardingId, (e.ToName, e.ToKind));
            edgeJson.Add(new JsonObject
            {
                ["from"] = e.FromOnboardingId,
                ["to"] = e.ToOnboardingId,
                ["type"] = e.EdgeType
            });
        }

        var nodeJson = new JsonArray();
        foreach (var id in dist.Keys.OrderBy(k => dist[k]).ThenBy(k => k, StringComparer.OrdinalIgnoreCase))
        {
            var (name, kind) = nodeInfo.GetValueOrDefault(id, (id, "UNKNOWN"));
            nodeJson.Add(new JsonObject
            {
                ["id"] = id,
                ["name"] = name,
                ["kind"] = kind,
                ["onboardingId"] = id
            });
        }

        return new JsonObject
        {
            ["kind"] = "RelationshipGraph",
            ["root"] = rootOnboardingId,
            ["depth"] = hops,
            ["nodes"] = nodeJson,
            ["edges"] = edgeJson
        };
    }
}
