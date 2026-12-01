using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Relationship Graph service (§20/§62) — persists the authoritative typed
/// edge set in MSSQL and serves graph + hierarchy views. Every mutation is
/// audited through the AuditFabric with a correlation id; edges are
/// soft-deleted (valid_to) and never hard-deleted.
/// </summary>
public class RelationshipGraphService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly RelationshipGraphEngine _engine;
    private readonly AuditFabric _audit;

    public RelationshipGraphService(
        OnboardingDbContext db,
        OnboardingService onboarding,
        RelationshipGraphEngine engine,
        AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _engine = engine; _audit = audit;
    }

    /// <summary>
    /// Add an edge. Both endpoints must resolve to real onboarding
    /// applications (fail closed on missing). Idempotent on the active
    /// (from, to, type) triple — re-adding returns the existing edge.
    /// </summary>
    public async Task<RelationshipEdgeEntity> AddEdgeAsync(
        string fromOnboardingId, string toOnboardingId, string edgeType,
        JsonObject? attributes, string actor, CancellationToken ct = default)
    {
        var errors = _engine.ValidateEdge(fromOnboardingId, toOnboardingId, edgeType);
        if (errors.Count > 0)
            throw new ArgumentException($"Invalid relationship edge: {string.Join("; ", errors)}");

        var from = await _onboarding.GetAsync(fromOnboardingId.Trim(), ct)
            ?? throw new KeyNotFoundException($"Edge source '{fromOnboardingId}' is not an onboarded party.");
        var to = await _onboarding.GetAsync(toOnboardingId.Trim(), ct)
            ?? throw new KeyNotFoundException($"Edge target '{toOnboardingId}' is not an onboarded party.");

        var type = RelationshipGraphEngine.NormalizeType(edgeType);
        var existing = await _db.Set<RelationshipEdgeEntity>().FirstOrDefaultAsync(e =>
            e.FromOnboardingId == from.OnboardingId
            && e.ToOnboardingId == to.OnboardingId
            && e.EdgeType == type
            && e.ValidTo == null, ct);
        if (existing is not null) return existing;

        var edge = new RelationshipEdgeEntity
        {
            FromOnboardingId = from.OnboardingId,
            FromName = from.EntityName,
            FromKind = from.Kind,
            ToOnboardingId = to.OnboardingId,
            ToName = to.EntityName,
            ToKind = to.Kind,
            EdgeType = type,
            AttributesJson = attributes?.ToJsonString() ?? "{}",
            CorrelationId = $"COR-{Guid.NewGuid():N}",
            CreatedBy = actor
        };
        _db.Set<RelationshipEdgeEntity>().Add(edge);

        await _audit.LogAsync("RelationshipEdgeAdded", actor, edge.CorrelationId,
            from.OnboardingId, from.CandidateTenantId,
            entityRef: edge.EdgeId.ToString(),
            detailJson: JsonSerializer.Serialize(new
            {
                edge.EdgeId, edge.FromOnboardingId, edge.FromKind,
                edge.ToOnboardingId, edge.ToKind, edge.EdgeType
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return edge;
    }

    /// <summary>
    /// Soft-delete an edge — sets valid_to, never removes the row, so the
    /// audit trail and historical graph views remain reconstructable.
    /// Idempotent: removing an already-closed edge is a no-op.
    /// </summary>
    public async Task<RelationshipEdgeEntity> RemoveEdgeAsync(
        Guid edgeId, string actor, CancellationToken ct = default)
    {
        var edge = await _db.Set<RelationshipEdgeEntity>()
            .FirstOrDefaultAsync(e => e.EdgeId == edgeId, ct)
            ?? throw new KeyNotFoundException($"Relationship edge '{edgeId}' not found.");

        if (edge.ValidTo is null)
        {
            edge.ValidTo = DateTime.UtcNow;
            await _audit.LogAsync("RelationshipEdgeRemoved", actor, edge.CorrelationId,
                edge.FromOnboardingId, entityRef: edge.EdgeId.ToString(),
                detailJson: JsonSerializer.Serialize(new
                {
                    edge.EdgeId, edge.FromOnboardingId, edge.ToOnboardingId,
                    edge.EdgeType, validTo = edge.ValidTo
                }, JsonOpts));
            await _db.SaveChangesAsync(ct);
        }
        return edge;
    }

    /// <summary>All edges incident on a party — inbound and outbound. Active only by default.</summary>
    public Task<List<RelationshipEdgeEntity>> EdgesForAsync(
        string onboardingId, bool includeExpired = false, CancellationToken ct = default)
        => _db.Set<RelationshipEdgeEntity>()
            .Where(e => e.FromOnboardingId == onboardingId || e.ToOnboardingId == onboardingId)
            .Where(e => includeExpired || e.ValidTo == null)
            .OrderBy(e => e.CreatedAt)
            .ToListAsync(ct);

    /// <summary>§62 graph view: bounded adjacency JSON around a root party.</summary>
    public async Task<JsonObject> GraphViewAsync(
        string rootOnboardingId, int depth = 3, CancellationToken ct = default)
    {
        var root = await _onboarding.GetAsync(rootOnboardingId, ct)
            ?? throw new KeyNotFoundException($"Graph root '{rootOnboardingId}' is not an onboarded party.");
        var edges = await _db.Set<RelationshipEdgeEntity>()
            .Where(e => e.ValidTo == null).ToListAsync(ct);
        return _engine.BuildSubgraph(
            edges.Select(ToGraphEdge).ToList(),
            root.OnboardingId, root.EntityName, root.Kind, depth);
    }

    /// <summary>
    /// §62 KoreNation hierarchy: KORENATION_ENTITY → KINGDOM → COUNTRY →
    /// REGULATOR/BANK → ENTITY → USER. Tree links come from
    /// ParentOnboardingId on applications plus authority edges
    /// (OWNS/CONTROLS/MANAGES/REGULATES/OPERATES/GUARANTEES/FUNDS flow down;
    /// REPORTS_TO/MEMBER_OF flow up). BANKS/SERVICES are peer relationships
    /// and do not create hierarchy links.
    /// </summary>
    public async Task<JsonObject> HierarchyViewAsync(CancellationToken ct = default)
    {
        var apps = await _db.Applications.ToListAsync(ct);
        var edges = await _db.Set<RelationshipEdgeEntity>()
            .Where(e => e.ValidTo == null).ToListAsync(ct);

        var byOnboardingId = apps
            .GroupBy(a => a.OnboardingId, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.First(), StringComparer.OrdinalIgnoreCase);
        var byAlias = apps
            .Where(a => !string.IsNullOrEmpty(a.CandidateTenantId))
            .GroupBy(a => a.CandidateTenantId, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.First().OnboardingId, StringComparer.OrdinalIgnoreCase);

        // parent onboarding id → ordered unique child onboarding ids
        var children = new Dictionary<string, HashSet<string>>(StringComparer.OrdinalIgnoreCase);
        var hasParent = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        void Link(string? parentId, string? childId)
        {
            if (parentId is null || childId is null) return;
            var parent = byOnboardingId.ContainsKey(parentId) ? parentId
                : byAlias.GetValueOrDefault(parentId);
            if (parent is null
                || !byOnboardingId.ContainsKey(childId)
                || string.Equals(parent, childId, StringComparison.OrdinalIgnoreCase)) return;
            if (!children.TryGetValue(parent, out var set))
                children[parent] = set = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            set.Add(childId);
            hasParent.Add(childId);
        }

        foreach (var app in apps)
            Link(app.ParentOnboardingId, app.OnboardingId);
        foreach (var e in edges)
        {
            if (RelationshipGraphEngine.AuthorityEdgeTypes.Contains(e.EdgeType))
                Link(e.FromOnboardingId, e.ToOnboardingId);
            else if (RelationshipGraphEngine.ReverseAuthorityEdgeTypes.Contains(e.EdgeType))
                Link(e.ToOnboardingId, e.FromOnboardingId);
        }

        var roots = apps
            .Where(a => !hasParent.Contains(a.OnboardingId))
            .OrderBy(a => KindRank(a.Kind)).ThenBy(a => a.EntityName, StringComparer.OrdinalIgnoreCase);

        var nodeCount = 0;
        var rootJson = new JsonArray();
        foreach (var root in roots)
            rootJson.Add(Node(root, new HashSet<string>(StringComparer.OrdinalIgnoreCase)));

        // Recursive builder — path set guards against link cycles.
        JsonObject Node(OnboardingApplicationEntity app, HashSet<string> path)
        {
            nodeCount++;
            var kids = new JsonArray();
            var node = new JsonObject
            {
                ["id"] = app.OnboardingId,
                ["onboardingId"] = app.OnboardingId,
                ["name"] = app.EntityName,
                ["kind"] = app.Kind,
                ["state"] = app.State
            };
            if (children.TryGetValue(app.OnboardingId, out var set) && path.Add(app.OnboardingId))
            {
                foreach (var childId in set
                    .Select(id => byOnboardingId.GetValueOrDefault(id))
                    .Where(c => c is not null)
                    .OrderBy(c => KindRank(c!.Kind)).ThenBy(c => c!.EntityName, StringComparer.OrdinalIgnoreCase))
                    kids.Add(Node(childId!, path));
                path.Remove(app.OnboardingId);
            }
            node["children"] = kids;
            return node;
        }

        return new JsonObject
        {
            ["kind"] = "OnboardingHierarchy",
            ["nodeCount"] = nodeCount,
            ["edgeCount"] = edges.Count,
            ["roots"] = rootJson
        };
    }

    /// <summary>§62 ordering: KORENATION_ENTITY → KINGDOM → COUNTRY → REGULATOR/BANK → ENTITY → USER.</summary>
    private static int KindRank(string? kind) => (kind ?? string.Empty).ToUpperInvariant() switch
    {
        "KORENATION_ENTITY" => 0,
        "KINGDOM" => 1,
        "COUNTRY" => 2,
        "REGULATOR" => 3,
        "BANK" => 4,
        "ENTITY" or "TENANT" or "VENDOR" => 5,
        "BENEFICIARY" => 6,
        "USER" => 7,
        _ => 9
    };

    private static RelationshipGraphEngine.GraphEdge ToGraphEdge(RelationshipEdgeEntity e)
        => new(e.EdgeId, e.FromOnboardingId, e.FromName, e.FromKind,
               e.ToOnboardingId, e.ToName, e.ToKind, e.EdgeType);
}
