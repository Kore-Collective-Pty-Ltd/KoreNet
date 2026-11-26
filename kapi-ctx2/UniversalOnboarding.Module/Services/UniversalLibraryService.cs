using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Seeding;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// KoreNet Universal Library service — the library-of-libraries (§3, §50–§60).
/// Owns canonical object persistence, graph traversal, universal search,
/// party-type assembly (bounded recommendation — nothing deploys here),
/// tenant capability truth states (§49, fail-closed on evidence), gap
/// detection, coverage and the machine-readable export bundle (§58).
/// </summary>
public class UniversalLibraryService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly AuditFabric _audit;
    private readonly UniversalLibraryEngine _engine = new();

    public UniversalLibraryService(OnboardingDbContext db, AuditFabric audit)
    {
        _db = db; _audit = audit;
    }

    // ---------- loading ----------

    public async Task<Dictionary<string, LibraryObjectEntity>> ObjectMapAsync(CancellationToken ct = default)
        => await _db.Set<LibraryObjectEntity>()
            .ToDictionaryAsync(o => o.CanonicalId, StringComparer.OrdinalIgnoreCase, ct);

    public Task<List<LibraryRelationshipEntity>> RelationshipListAsync(CancellationToken ct = default)
        => _db.Set<LibraryRelationshipEntity>().ToListAsync(ct);

    // ---------- seed ----------

    public record SeedResult(int Objects, int Added, int Updated, int Relationships, int RelationshipsAdded);

    /// <summary>
    /// Idempotent upsert of the canonical seed. Existing objects refresh in
    /// place keyed by canonical_id; derived edges are added when missing —
    /// edges are never deleted so operator-curated relationships survive.
    /// </summary>
    public async Task<SeedResult> SeedAsync(string actor, CancellationToken ct = default)
    {
        var seed = UniversalLibrarySeed.Objects();
        var existing = await _db.Set<LibraryObjectEntity>()
            .ToDictionaryAsync(x => x.CanonicalId, StringComparer.OrdinalIgnoreCase, ct);

        var added = 0;
        var updated = 0;
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var obj in seed)
        {
            if (!seen.Add(obj.CanonicalId)) continue; // defensive: seed dupes are a gap, not a crash
            if (existing.TryGetValue(obj.CanonicalId, out var row))
            {
                row.ObjectType = obj.ObjectType; row.Name = obj.Name; row.Code = obj.Code;
                row.Description = obj.Description; row.Category = obj.Category;
                row.Subcategory = obj.Subcategory; row.Version = obj.Version;
                row.LifecycleStatus = obj.LifecycleStatus; row.AvailabilityStatus = obj.AvailabilityStatus;
                row.Owner = obj.Owner; row.ParentCanonicalId = obj.ParentCanonicalId;
                row.DetailJson = obj.DetailJson; row.DependenciesJson = obj.DependenciesJson;
                row.RecommendedDependenciesJson = obj.RecommendedDependenciesJson;
                row.ConflictsJson = obj.ConflictsJson; row.MappingsJson = obj.MappingsJson;
                row.TechnicalMappingsJson = obj.TechnicalMappingsJson;
                row.TagsJson = obj.TagsJson; row.IndustriesJson = obj.IndustriesJson;
                row.PartyTypesJson = obj.PartyTypesJson; row.JurisdictionsJson = obj.JurisdictionsJson;
                row.OmegaFullState = obj.OmegaFullState; row.OmegaFinalClass = obj.OmegaFinalClass;
                row.UpdatedAt = DateTime.UtcNow;
                updated++;
            }
            else
            {
                _db.Set<LibraryObjectEntity>().Add(obj);
                added++;
            }
        }

        var desired = UniversalLibrarySeed.MaterializeRelationships(seed);
        var existingEdges = await _db.Set<LibraryRelationshipEntity>()
            .Select(r => new { r.FromCanonicalId, r.ToCanonicalId, r.RelationshipType })
            .ToListAsync(ct);
        var edgeKeys = existingEdges
            .Select(e => $"{e.FromCanonicalId}|{e.ToCanonicalId}|{e.RelationshipType}")
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var relAdded = 0;
        foreach (var edge in desired)
        {
            var key = $"{edge.FromCanonicalId}|{edge.ToCanonicalId}|{edge.RelationshipType}";
            if (edgeKeys.Add(key))
            {
                _db.Set<LibraryRelationshipEntity>().Add(edge);
                relAdded++;
            }
        }

        await _audit.LogAsync("UniversalLibrarySeeded", actor, $"COR-{Guid.NewGuid():N}",
            detailJson: JsonSerializer.Serialize(new
            {
                objects = seed.Count, added, updated,
                relationships = desired.Count, relationshipsAdded = relAdded
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return new SeedResult(seen.Count, added, updated, desired.Count, relAdded);
    }

    // ---------- catalogue queries ----------

    public Task<List<LibraryObjectEntity>> ListAsync(
        string? objectType, string? category, int limit, CancellationToken ct = default)
    {
        var q = _db.Set<LibraryObjectEntity>().AsQueryable();
        if (!string.IsNullOrWhiteSpace(objectType))
            q = q.Where(o => o.ObjectType == objectType.ToUpperInvariant());
        if (!string.IsNullOrWhiteSpace(category))
            q = q.Where(o => o.Category == category);
        return q.OrderBy(o => o.CanonicalId).Take(Math.Clamp(limit, 1, 2000)).ToListAsync(ct);
    }

    public async Task<LibraryObjectEntity> GetAsync(string canonicalId, CancellationToken ct = default)
        => await _db.Set<LibraryObjectEntity>()
            .FirstOrDefaultAsync(o => o.CanonicalId == canonicalId, ct)
           ?? throw new KeyNotFoundException($"Library object '{canonicalId}' not found.");

    public async Task<List<LibraryObjectEntity>> ChildrenAsync(string canonicalId, CancellationToken ct = default)
        => await _db.Set<LibraryObjectEntity>()
            .Where(o => o.ParentCanonicalId == canonicalId)
            .OrderBy(o => o.Code).ToListAsync(ct);

    /// <summary>Bidirectional graph neighbourhood: containment + typed edges, bounded depth.</summary>
    public async Task<JsonObject> GraphAsync(string canonicalId, int depth, CancellationToken ct = default)
    {
        depth = Math.Clamp(depth, 1, 3);
        var map = await ObjectMapAsync(ct);
        var rels = await RelationshipListAsync(ct);
        if (!map.ContainsKey(canonicalId))
            throw new KeyNotFoundException($"Library object '{canonicalId}' not found.");

        var nodes = new Dictionary<string, LibraryObjectEntity>(StringComparer.OrdinalIgnoreCase);
        var edges = new List<JsonObject>();
        var edgeSeen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var frontier = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { canonicalId };

        for (var d = 0; d <= depth; d++)
        {
            var next = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var id in frontier)
            {
                if (!map.TryGetValue(id, out var obj) || !nodes.TryAdd(id, obj)) continue;
                if (obj.ParentCanonicalId is not null) next.Add(obj.ParentCanonicalId);
                foreach (var child in map.Values.Where(v => v.ParentCanonicalId == id))
                    next.Add(child.CanonicalId);
            }
            frontier = next;
            if (frontier.Count == 0) break;
        }

        var nodeIds = nodes.Keys.ToHashSet(StringComparer.OrdinalIgnoreCase);
        foreach (var r in rels)
        {
            if (!nodeIds.Contains(r.FromCanonicalId) && !nodeIds.Contains(r.ToCanonicalId)) continue;
            if (map.TryGetValue(r.FromCanonicalId, out var f)) nodes.TryAdd(r.FromCanonicalId, f);
            if (map.TryGetValue(r.ToCanonicalId, out var t)) nodes.TryAdd(r.ToCanonicalId, t);
            if (edgeSeen.Add($"{r.FromCanonicalId}|{r.ToCanonicalId}|{r.RelationshipType}"))
                edges.Add(new JsonObject
                {
                    ["from"] = r.FromCanonicalId, ["to"] = r.ToCanonicalId,
                    ["type"] = r.RelationshipType
                });
        }

        return new JsonObject
        {
            ["root"] = canonicalId,
            ["depth"] = depth,
            ["nodes"] = new JsonArray(nodes.Values
                .OrderBy(n => n.CanonicalId)
                .Select(n => (JsonNode)ToNode(n)).ToArray()),
            ["edges"] = new JsonArray(edges.ToArray())
        };
    }

    public async Task<List<UniversalLibraryEngine.SearchHit>> SearchAsync(string query, CancellationToken ct = default)
    {
        var objects = await _db.Set<LibraryObjectEntity>().ToListAsync(ct);
        var rels = await RelationshipListAsync(ct);
        return _engine.Search(query, objects, rels);
    }

    public async Task<List<LibraryObjectEntity>> QuestionsAsync(string? partyType, CancellationToken ct = default)
        => _engine.QuestionsFor(partyType, await _db.Set<LibraryObjectEntity>().ToListAsync(ct));

    // ---------- assembly / recommendation (§27–§28, §52) ----------

    /// <summary>
    /// Assemble a party-type capability plan. Read-only recommendation —
    /// returns the plan + desired-state fragment; recording selections is a
    /// separate explicit call (<see cref="SelectAsync"/>).
    /// </summary>
    public async Task<UniversalLibraryEngine.AssemblyPlan> AssembleAsync(
        string partyType, string? template, JsonObject? answers, CancellationToken ct = default)
    {
        var objects = await ObjectMapAsync(ct);
        var rels = await RelationshipListAsync(ct);
        return _engine.Assemble(partyType, template, answers ?? new JsonObject(), objects, rels);
    }

    // ---------- gaps & coverage (§59–§60) ----------

    public async Task<List<UniversalLibraryEngine.GapItem>> GapsAsync(CancellationToken ct = default)
        => _engine.DetectGaps(await ObjectMapAsync(ct), await RelationshipListAsync(ct));

    public async Task<JsonObject> CoverageAsync(CancellationToken ct = default)
    {
        var objects = await _db.Set<LibraryObjectEntity>().ToListAsync(ct);
        var rels = await RelationshipListAsync(ct);
        var gaps = _engine.DetectGaps(
            objects.ToDictionary(o => o.CanonicalId, StringComparer.OrdinalIgnoreCase), rels);
        var tenants = await _db.Set<TenantCapabilityEntity>()
            .GroupBy(t => t.State)
            .Select(g => new { State = g.Key, Count = g.Count() })
            .ToListAsync(ct);

        var byType = objects.GroupBy(o => o.ObjectType)
            .ToDictionary(g => g.Key, g => g.Count());
        var inboundTrains = rels.Where(r => r.RelationshipType == "TRAINS")
            .Select(r => r.ToCanonicalId).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var academyCovered = objects.Where(o => o.ObjectType is "PRODUCT" or "MODULE")
            .Count(o => inboundTrains.Contains(o.CanonicalId)
                        || UniversalLibraryEngine.MappingList(o, "academyMappings").Count > 0);
        var teachable = objects.Count(o => o.ObjectType is "PRODUCT" or "MODULE");
        var inboundCert = rels.Where(r => r.RelationshipType == "CERTIFIES")
            .Select(r => r.ToCanonicalId).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var specialties = objects.Where(o => o.ObjectType == "SPECIALTY").ToList();
        var certCovered = specialties.Count(s => inboundCert.Contains(s.CanonicalId));
        var partyTypes = objects.Where(o => o.ObjectType == "PARTY_TYPE").ToList();
        var templateCovered = partyTypes.Count(p =>
            UniversalLibraryEngine.Detail(p)["defaultTemplate"] is not null
            || UniversalLibraryEngine.Detail(p)["defaultTemplateKey"] is not null);
        var verified = objects.Count(o => o.VerifiedAt is not null || o.AuditState == "VERIFIED");

        static double Pct(int part, int whole) => whole == 0 ? 0 : Math.Round(100.0 * part / whole, 1);

        return new JsonObject
        {
            ["objects"] = new JsonObject
            {
                ["total"] = objects.Count,
                ["byType"] = new JsonObject(byType
                    .Select(kv => new KeyValuePair<string, JsonNode?>(
                        kv.Key, JsonValue.Create(kv.Value))).ToArray())
            },
            ["tenantTruthStates"] = new JsonObject(tenants
                .Select(t => new KeyValuePair<string, JsonNode?>(t.State, JsonValue.Create(t.Count))).ToArray()),
            ["gaps"] = new JsonObject
            {
                ["total"] = gaps.Count,
                ["bySeverity"] = new JsonObject(gaps.GroupBy(g => g.Severity)
                    .Select(g => new KeyValuePair<string, JsonNode?>(g.Key, JsonValue.Create(g.Count()))).ToArray())
            },
            ["coverage"] = new JsonObject
            {
                ["academyCoveragePct"] = Pct(academyCovered, teachable),
                ["certificationCoveragePct"] = Pct(certCovered, specialties.Count),
                ["templateCoveragePct"] = Pct(templateCovered, partyTypes.Count),
                ["auditVerifiedPct"] = Pct(verified, objects.Count),
                ["omegaFullCoveragePct"] = Pct(objects.Count(o => o.OmegaFullState == "REGISTERED"), objects.Count),
                ["omegaFinalCoveragePct"] = Pct(objects.Count(o => !string.IsNullOrEmpty(o.OmegaFinalClass)), objects.Count)
            }
        };
    }

    // ---------- tenant capabilities (§47–§49) ----------

    /// <summary>
    /// Record SELECTED tenant capabilities for an onboarding. Fails closed on
    /// unknown canonical ids; idempotent per (onboarding, canonical_id).
    /// </summary>
    public async Task<List<TenantCapabilityEntity>> SelectAsync(
        string onboardingId, string? tenantId, IEnumerable<string> canonicalIds,
        string actor, CancellationToken ct = default)
    {
        var ids = canonicalIds.Distinct(StringComparer.OrdinalIgnoreCase).ToList();
        var objects = await ObjectMapAsync(ct);
        var missing = ids.Where(id => !objects.ContainsKey(id)).ToList();
        if (missing.Count > 0)
            throw new ArgumentException(
                $"Unknown library objects: {string.Join(", ", missing)} — selection is fail-closed.");

        var existing = await _db.Set<TenantCapabilityEntity>()
            .Where(t => t.OnboardingId == onboardingId)
            .ToDictionaryAsync(t => t.CanonicalId, StringComparer.OrdinalIgnoreCase, ct);

        var rows = new List<TenantCapabilityEntity>();
        foreach (var id in ids)
        {
            if (existing.TryGetValue(id, out var row))
            {
                rows.Add(row);
                continue;
            }
            row = new TenantCapabilityEntity
            {
                OnboardingId = onboardingId,
                TenantId = tenantId ?? string.Empty,
                CanonicalId = id,
                State = "SELECTED",
                SelectedBy = actor
            };
            _db.Set<TenantCapabilityEntity>().Add(row);
            rows.Add(row);
        }

        await _audit.LogAsync("CapabilitiesSelected", actor, $"COR-{Guid.NewGuid():N}",
            onboardingId, tenantId,
            detailJson: JsonSerializer.Serialize(new { selected = ids.Count }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return rows;
    }

    /// <summary>
    /// Advance a tenant capability truth state. Fail-closed: illegal transitions
    /// and missing evidence are rejected (DEPLOYED/CONNECTED/ACTIVE require
    /// evidence refs; ACTIVE additionally requires verified=true — §49/§62).
    /// </summary>
    public async Task<TenantCapabilityEntity> TransitionAsync(
        Guid tenantCapabilityId, string newState, JsonObject? evidence,
        string actor, CancellationToken ct = default)
    {
        var cap = await _db.Set<TenantCapabilityEntity>()
            .FirstOrDefaultAsync(t => t.TenantCapabilityId == tenantCapabilityId, ct)
            ?? throw new KeyNotFoundException($"Tenant capability '{tenantCapabilityId}' not found.");

        var target = (newState ?? string.Empty).Trim().ToUpperInvariant();
        if (!UniversalLibraryEngine.St.All.Contains(target, StringComparer.OrdinalIgnoreCase))
            throw new ArgumentException($"Unknown state '{newState}'.");
        if (!UniversalLibraryEngine.CanTransition(cap.State, target))
            throw new InvalidOperationException(
                $"Illegal transition {cap.State} → {target} for {cap.CanonicalId}.");

        var refs = evidence?["refs"] is JsonArray arr
            ? arr.Select(n => n?.GetValue<string>()).Where(s => !string.IsNullOrWhiteSpace(s)).ToList()
            : new List<string?>();
        var verified = evidence?["verified"] is JsonValue v && v.TryGetValue<bool>(out var b) && b;

        if (UniversalLibraryEngine.EvidenceRequired.Contains(target) && refs.Count == 0)
            throw new InvalidOperationException(
                $"State {target} requires evidence refs — states are earned by evidence, never asserted (§49).");
        if (target == "ACTIVE" && !verified)
            throw new InvalidOperationException(
                "ACTIVE (operationally verified) requires evidence with verified=true.");

        var previous = cap.State;
        cap.State = target;
        cap.EvidenceJson = evidence?.ToJsonString(JsonOpts) ?? cap.EvidenceJson;
        cap.StateChangedAt = DateTime.UtcNow;
        if (target == "ACTIVE") cap.VerifiedAt = DateTime.UtcNow;

        await _audit.LogAsync("CapabilityStateChanged", actor, $"COR-{Guid.NewGuid():N}",
            cap.OnboardingId, cap.TenantId,
            entityRef: cap.CanonicalId, previousState: previous, newState: target,
            detailJson: JsonSerializer.Serialize(new { refs, verified }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return cap;
    }

    public Task<List<TenantCapabilityEntity>> TenantCapabilitiesAsync(
        string onboardingId, CancellationToken ct = default)
        => _db.Set<TenantCapabilityEntity>()
            .Where(t => t.OnboardingId == onboardingId)
            .OrderBy(t => t.CanonicalId).ToListAsync(ct);

    // ---------- export (§58) ----------

    /// <summary>
    /// Machine-readable library bundle — every §58 library as a grouped view
    /// over the same canonical objects (single source of truth).
    /// </summary>
    public async Task<JsonObject> ExportAsync(CancellationToken ct = default)
    {
        var objects = await _db.Set<LibraryObjectEntity>().OrderBy(o => o.CanonicalId).ToListAsync(ct);
        var rels = await RelationshipListAsync(ct);

        JsonArray Of(string type) => new(objects.Where(o => o.ObjectType == type)
            .Select(o => (JsonNode)ToNode(o)).ToArray());
        JsonArray Ancestry(string productCode)
        {
            var prefix = $"KORE://PRODUCT/{productCode}";
            return new JsonArray(objects
                .Where(o => o.CanonicalId == prefix || DescendsFrom(o, prefix))
                .Select(o => (JsonNode)ToNode(o)).ToArray());
            bool DescendsFrom(LibraryObjectEntity o2, string root)
            {
                for (var p = o2.ParentCanonicalId; p is not null;)
                {
                    if (p == root) return true;
                    p = objects.FirstOrDefault(x => x.CanonicalId == p)?.ParentCanonicalId;
                }
                return false;
            }
        }
        JsonArray Cats(params string[] cats) => new(objects
            .Where(o => cats.Contains(o.Category, StringComparer.OrdinalIgnoreCase))
            .Select(o => (JsonNode)ToNode(o)).ToArray());

        return new JsonObject
        {
            ["schema"] = "korenet.universal-library-export/v1",
            ["generated"] = DateTime.UtcNow,
            ["korenet_universal_library"] = new JsonObject
            {
                ["objects"] = new JsonArray(objects.Select(o => (JsonNode)ToNode(o)).ToArray()),
                ["relationships"] = new JsonArray(rels.Select(r => (JsonNode)new JsonObject
                {
                    ["from"] = r.FromCanonicalId, ["to"] = r.ToCanonicalId, ["type"] = r.RelationshipType
                }).ToArray())
            },
            ["korenet_products"] = Of("PRODUCT"),
            ["korenet_modules"] = Of("MODULE"),
            ["korenet_features"] = Of("FEATURE"),
            ["korenet_addons"] = Of("ADDON"),
            ["korenet_financial_library"] = Cats("banking", "payments", "finance", "assets"),
            ["korenet_central_bank_library"] = Ancestry("CENTRAL-BANK"),
            ["korenet_national_payments_library"] = Ancestry("NATIONAL-PAYMENTS"),
            ["korenet_regulatory_library"] = Cats("regulatory", "compliance"),
            ["korenet_sovereign_library"] = Cats("sovereign"),
            ["korenet_securities_library"] = Cats("securities"),
            ["korenet_enterprise_library"] = Cats("enterprise", "mobility"),
            ["korenet_industry_library"] = new JsonArray(objects
                .Where(o => o.ObjectType == "ADDON" &&
                    (UniversalLibraryEngine.Detail(o)["addonType"]?.GetValue<string>() ?? "")
                        .Contains("PACK", StringComparison.OrdinalIgnoreCase))
                .Select(o => (JsonNode)ToNode(o)).ToArray()),
            ["korenet_party_types"] = Of("PARTY_TYPE"),
            ["korenet_templates"] = Of("TEMPLATE"),
            ["korenet_roles"] = Of("ROLE"),
            ["kore_academy_courses"] = Of("COURSE"),
            ["kore_academy_specialties"] = Of("SPECIALTY"),
            ["kore_academy_certifications"] = Of("CERTIFICATION"),
            ["kore_academy_exams"] = Of("EXAM"),
            ["korenet_connectors"] = Of("CONNECTOR"),
            ["korenet_workflows"] = Of("WORKFLOW"),
            ["korenet_runbooks"] = Of("RUNBOOK"),
            ["korenet_playbooks"] = Of("PLAYBOOK"),
            ["korenet_policies"] = Of("POLICY"),
            ["korenet_controls"] = Of("CONTROL"),
            ["korenet_dashboards"] = Of("DASHBOARD"),
            ["korenet_data_objects"] = Of("DATA_OBJECT"),
            ["korenet_country_packs"] = Of("COUNTRY_PACK"),
            ["korenet_regulatory_packs"] = Of("REGULATORY_PACK"),
            ["korenet_questions"] = Of("QUESTION")
        };
    }

    internal static JsonObject ToNode(LibraryObjectEntity o)
    {
        var node = new JsonObject
        {
            ["libraryObjectId"] = o.LibraryObjectId,
            ["canonicalId"] = o.CanonicalId,
            ["objectType"] = o.ObjectType,
            ["name"] = o.Name,
            ["code"] = o.Code,
            ["description"] = o.Description,
            ["category"] = o.Category,
            ["subcategory"] = o.Subcategory,
            ["version"] = o.Version,
            ["lifecycleStatus"] = o.LifecycleStatus,
            ["availabilityStatus"] = o.AvailabilityStatus,
            ["owner"] = o.Owner,
            ["parentCanonicalId"] = o.ParentCanonicalId,
            ["omegaFullState"] = o.OmegaFullState,
            ["omegaFinalClass"] = o.OmegaFinalClass,
            ["auditState"] = o.AuditState,
            ["createdAt"] = o.CreatedAt,
            ["updatedAt"] = o.UpdatedAt,
            ["verifiedAt"] = o.VerifiedAt
        };
        foreach (var (key, raw) in new Dictionary<string, string>
        {
            ["detail"] = o.DetailJson, ["dependencies"] = o.DependenciesJson,
            ["recommendedDependencies"] = o.RecommendedDependenciesJson,
            ["conflicts"] = o.ConflictsJson, ["mappings"] = o.MappingsJson,
            ["technicalMappings"] = o.TechnicalMappingsJson, ["tags"] = o.TagsJson,
            ["industries"] = o.IndustriesJson, ["partyTypes"] = o.PartyTypesJson,
            ["jurisdictions"] = o.JurisdictionsJson
        })
        {
            try { node[key] = JsonNode.Parse(raw); }
            catch (JsonException) { node[key] = raw; }
        }
        return node;
    }
}
