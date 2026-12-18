using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Sovereign onboarding orchestration (§16–§17): COUNTRY and KINGDOM roots
/// auto-initiate child applications for every declared institution slot and
/// link them via <c>parent_onboarding_id</c>. The resolved children map is
/// persisted on the root payload (<c>payload.children</c>), every child is
/// stamped <c>payload.sovereignSlot</c>, and all sovereign applications carry
/// <c>payload.databaseTopologyHint = "dedicated"</c> — the DSM engine already
/// auto-upgrades COUNTRY/KINGDOM kinds to dedicated MSSQL at manifest time.
/// Children enter via the <c>sovereign_invitation</c> channel.
/// </summary>
public class SovereignOnboardingService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;

    public SovereignOnboardingService(
        OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _audit = audit;
    }

    public sealed record SovereignChildInfo(
        string Slot, string OnboardingId, string CandidateTenantId, string Kind,
        string Subtype, string EntityName, string CorrelationId);

    public sealed record SovereignInitiateResult(
        OnboardingApplicationEntity Root,
        IReadOnlyList<SovereignChildInfo> Children,
        IReadOnlyList<string> MissingRecommendedSlots);

    public sealed record SovereignSummary(
        string OnboardingId, string Kind, string Subtype, string EntityName,
        string State, string Jurisdiction, string? DatabaseTopologyHint,
        IReadOnlyDictionary<string, List<SovereignChildInfo>> ChildrenBySlot,
        IReadOnlyList<string> PopulatedSlots,
        IReadOnlyList<string> MissingSlots,
        double Completeness);

    /// <summary>
    /// Initiate a sovereign root and one child application per declared
    /// institution (§16–§17). Payload validation fails closed — errors block
    /// initiation; missing recommended slots are returned, never fatal.
    /// Idempotent-safe on retry: children already linked under the root are
    /// not re-created (matched on kind+subtype+entityName).
    /// </summary>
    public async Task<SovereignInitiateResult> InitiateAsync(
        string kind, JsonObject? payload, string actor, string entryChannel = "admin",
        CancellationToken ct = default)
    {
        var k = (kind ?? string.Empty).Trim().ToUpperInvariant();
        if (k is not (SovereignHierarchyEngine.Country or SovereignHierarchyEngine.Kingdom))
            throw new ArgumentException(
                $"Kind '{kind}' is not sovereign — expected COUNTRY or KINGDOM.", nameof(kind));

        var doc = payload is null
            ? new JsonObject()
            : JsonNode.Parse(payload.ToJsonString())!.AsObject();

        var validation = SovereignHierarchyEngine.ValidateSovereignPayload(k, doc);
        if (!validation.Ok)
            throw new ArgumentException(
                $"Sovereign {k} payload invalid: {string.Join("; ", validation.Errors)}");

        var entityName = ResolveString(doc, "entityName", "name",
            "sovereignAuthority.name", "monarch.name", "royalHouse.name", "houseName")
            ?? throw new ArgumentException(
                $"Sovereign {k} payload must declare an entity name (entityName / sovereignAuthority.name / houseName).");
        var jurisdiction = ResolveString(doc, "jurisdiction",
            "sovereignAuthority.jurisdiction", "dataSovereignty.jurisdiction") ?? string.Empty;
        var subtype = ResolveString(doc, "subtype") ?? k.ToLowerInvariant();

        // Sovereign workloads always run dedicated MSSQL topology; DsmService
        // also auto-upgrades COUNTRY/KINGDOM kinds at DSM generation (§31).
        doc["databaseTopologyHint"] = "dedicated";

        var root = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: k, Subtype: subtype, EntityName: entityName, Jurisdiction: jurisdiction,
            EntryChannel: string.IsNullOrWhiteSpace(entryChannel) ? "admin" : entryChannel,
            TemplateKey: ResolveString(doc, "templateKey"), Payload: doc,
            ParentOnboardingId: null, IdempotencyKey: ResolveString(doc, "idempotencyKey"),
            Actor: actor), ct);

        var existing = await _db.Applications
            .Where(a => a.ParentOnboardingId == root.OnboardingId)
            .ToListAsync(ct);

        var children = new List<SovereignChildInfo>();
        var childrenMap = new JsonObject();
        foreach (var d in SovereignHierarchyEngine.EnumerateDeclaredChildren(k, doc))
        {
            var childPayload = BuildChildPayload(d, root);
            var childName = ChildName(d);
            var childJurisdiction = ResolveString(childPayload, "jurisdiction") ?? jurisdiction;

            var child = existing.FirstOrDefault(a =>
                    a.Kind == d.ChildKind
                    && string.Equals(a.Subtype, d.ChildSubtype, StringComparison.OrdinalIgnoreCase)
                    && string.Equals(a.EntityName, childName, StringComparison.Ordinal))
                ?? await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
                    Kind: d.ChildKind, Subtype: d.ChildSubtype, EntityName: childName,
                    Jurisdiction: childJurisdiction, EntryChannel: "sovereign_invitation",
                    TemplateKey: ResolveString(childPayload, "templateKey"),
                    Payload: childPayload, ParentOnboardingId: root.OnboardingId,
                    IdempotencyKey: null, Actor: actor), ct);

            children.Add(new SovereignChildInfo(d.Slot, child.OnboardingId,
                child.CandidateTenantId, child.Kind, child.Subtype,
                child.EntityName, child.CorrelationId));

            var arr = childrenMap[d.Slot] as JsonArray ?? new JsonArray();
            arr.Add(new JsonObject
            {
                ["onboardingId"] = child.OnboardingId,
                ["candidateTenantId"] = child.CandidateTenantId,
                ["kind"] = child.Kind,
                ["subtype"] = child.Subtype,
                ["entityName"] = child.EntityName
            });
            childrenMap[d.Slot] = arr;

            await _audit.LogAsync("SovereignChildLinked", actor, root.CorrelationId,
                root.OnboardingId, root.CandidateTenantId, entityRef: child.OnboardingId,
                detailJson: JsonSerializer.Serialize(new
                {
                    slot = d.Slot, child.Kind, child.Subtype, child.EntityName,
                    parent = root.OnboardingId, sourcePath = d.Path
                }, JsonOpts), ct: ct);
        }

        // Resolved children map persists on the root payload (payload.children).
        doc["children"] = childrenMap;
        root.PayloadJson = doc.ToJsonString();
        root.UpdatedAt = DateTime.UtcNow;

        await _audit.LogAsync("SovereignHierarchyInitiated", actor, root.CorrelationId,
            root.OnboardingId, root.CandidateTenantId, newState: root.State,
            detailJson: JsonSerializer.Serialize(new
            {
                kind = k, childCount = children.Count,
                slots = children.GroupBy(c => c.Slot)
                    .ToDictionary(g => g.Key, g => g.Count()),
                validation.MissingRecommendedSlots,
                databaseTopologyHint = "dedicated"
            }, JsonOpts), ct: ct);

        await _db.SaveChangesAsync(ct);
        return new SovereignInitiateResult(root, children, validation.MissingRecommendedSlots);
    }

    /// <summary>Nested hierarchy tree rooted at the application (§16–§17).</summary>
    public async Task<JsonObject> TreeAsync(string onboardingId, CancellationToken ct = default)
    {
        var root = await _onboarding.RequireAsync(onboardingId, ct);
        var descendants = await DescendantsAsync(root.OnboardingId, ct);
        return SovereignHierarchyEngine.BuildHierarchyTree(root, descendants);
    }

    /// <summary>
    /// Slot-level summary: root, children grouped by slot, and a completeness
    /// score = populated slots / total slots declared for the kind (§16–§17).
    /// </summary>
    public async Task<SovereignSummary> SovereignSummaryAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var root = await _onboarding.RequireAsync(onboardingId, ct);
        var children = await _db.Applications
            .Where(a => a.ParentOnboardingId == root.OnboardingId)
            .OrderBy(a => a.CreatedAt).ToListAsync(ct);

        var bySlot = new Dictionary<string, List<SovereignChildInfo>>(StringComparer.OrdinalIgnoreCase);
        foreach (var c in children)
        {
            var slot = SovereignHierarchyEngine.SlotOf(c, root.Kind) ?? "UNASSIGNED";
            if (!bySlot.TryGetValue(slot, out var list))
                bySlot[slot] = list = new List<SovereignChildInfo>();
            list.Add(new SovereignChildInfo(slot, c.OnboardingId, c.CandidateTenantId,
                c.Kind, c.Subtype, c.EntityName, c.CorrelationId));
        }

        var slots = SovereignHierarchyEngine.SlotsFor(root.Kind);
        var populated = bySlot.Keys.Where(s => s != "UNASSIGNED")
            .OrderBy(s => s, StringComparer.OrdinalIgnoreCase).ToList();
        var missing = slots.Select(s => s.Slot)
            .Where(s => !bySlot.ContainsKey(s))
            .OrderBy(s => s, StringComparer.OrdinalIgnoreCase).ToList();
        var completeness = slots.Count == 0 ? 0d : (double)populated.Count / slots.Count;

        var rootPayload = JsonNode.Parse(root.PayloadJson) as JsonObject ?? new JsonObject();
        return new SovereignSummary(
            root.OnboardingId, root.Kind, root.Subtype, root.EntityName, root.State,
            root.Jurisdiction,
            rootPayload["databaseTopologyHint"]?.GetValue<string>(),
            bySlot, populated, missing, Math.Round(completeness, 4));
    }

    private async Task<List<OnboardingApplicationEntity>> DescendantsAsync(
        string rootId, CancellationToken ct)
    {
        var all = new List<OnboardingApplicationEntity>();
        var visited = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { rootId };
        var frontier = new List<string> { rootId };
        while (frontier.Count > 0)
        {
            var level = await _db.Applications
                .Where(a => a.ParentOnboardingId != null && frontier.Contains(a.ParentOnboardingId))
                .ToListAsync(ct);
            var next = new List<string>();
            foreach (var a in level)
                if (visited.Add(a.OnboardingId))
                {
                    all.Add(a);
                    next.Add(a.OnboardingId);
                }
            frontier = next;
        }
        return all;
    }

    private static JsonObject BuildChildPayload(
        SovereignHierarchyEngine.DeclaredChild d, OnboardingApplicationEntity root)
    {
        var obj = d.Item is JsonObject o
            ? JsonNode.Parse(o.ToJsonString())!.AsObject()
            : new JsonObject();
        if (d.Item is JsonValue v && v.TryGetValue<string>(out var s))
            obj["name"] = s;
        obj["sovereignSlot"] = d.Slot;
        obj["parentSovereign"] = root.OnboardingId;
        // Children of a sovereign root inherit dedicated MSSQL isolation.
        obj["databaseTopologyHint"] = "dedicated";
        return obj;
    }

    private static string ChildName(SovereignHierarchyEngine.DeclaredChild d)
        => (d.Item as JsonObject) is { } o && SovereignHierarchyEngine.NameOf(o) is { } n
            ? n
            : d.Item is JsonValue v && v.TryGetValue<string>(out var s) && !string.IsNullOrWhiteSpace(s)
                ? s
                : $"{d.ChildSubtype} #{d.Index + 1}";

    private static string? ResolveString(JsonObject doc, params string[] paths)
    {
        foreach (var p in paths)
            if (SovereignHierarchyEngine.Find(doc, p) is JsonValue v
                && v.TryGetValue<string>(out var s) && !string.IsNullOrWhiteSpace(s))
                return s;
        return null;
    }
}
