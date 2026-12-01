using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Schema Registry service (§52) — versioned JSON Schema contracts for every
/// onboarding-facing payload family: DSM, OSM, initiation payloads, lifecycle
/// events, and module/capability/template/policy metadata.
///
/// Rules enforced here (engine does the pure validation):
///  - every schema document must pass SchemaRegistryEngine.ValidateSchemaDocument;
///  - registration is monotonic: next version = max(version) + 1 per schema_key;
///  - a new version is gated by CheckCompatibility against the latest PUBLISHED
///    version — incompatible candidates are rejected with the break list;
///  - PUBLISHED rows are immutable; evolution is a new version row;
///  - every material change is audited through the AuditFabric.
/// </summary>
public class SchemaRegistryService : IScopedService
{
    /// <summary>Domains admitted by registry.schema_definitions (§52).</summary>
    public static readonly IReadOnlySet<string> Domains = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
    {
        "onboarding", "dsm", "osm", "api", "event", "module", "capability", "template", "policy"
    };

    /// <summary>Compatibility modes admitted by registry.schema_definitions (§52).</summary>
    public static readonly IReadOnlySet<string> CompatibilityModes = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
    {
        "backward", "forward", "full", "none"
    };

    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly AuditFabric _audit;

    public SchemaRegistryService(OnboardingDbContext db, AuditFabric audit)
    {
        _db = db; _audit = audit;
    }

    public record InstanceValidationResult(string Key, int Version, bool Valid, List<string> Errors);
    public record CanonicalSeedResult(int Added, int Updated, int Unchanged, List<string> Keys);

    /// <summary>
    /// Register the next version of a schema. next version = max(version) + 1.
    /// The candidate must be a well-formed schema document and — when a
    /// PUBLISHED version already exists for the key — satisfy the declared
    /// compatibility mode against that latest published version.
    /// draft=true persists the row as DRAFT (visible but not the compat gate
    /// baseline); otherwise the row lands PUBLISHED immediately.
    /// </summary>
    public async Task<SchemaDefinitionEntity> RegisterAsync(
        string key, string domain, string schemaJson, string compatibility,
        string actor, bool draft = false, CancellationToken ct = default)
    {
        var normalizedKey = NormalizeKey(key);
        var normalizedDomain = NormalizeDomain(domain);
        var normalizedCompat = NormalizeCompatibility(compatibility);

        var errors = SchemaRegistryEngine.ValidateSchemaDocument(schemaJson);
        if (errors.Count > 0)
            throw new ArgumentException(
                $"schema '{normalizedKey}' failed document validation: {string.Join("; ", errors)}");

        var versions = await _db.Set<SchemaDefinitionEntity>()
            .Where(s => s.SchemaKey == normalizedKey)
            .ToListAsync(ct);

        var latestPublished = versions
            .Where(s => s.Status == "PUBLISHED")
            .OrderByDescending(s => s.Version)
            .FirstOrDefault();

        if (latestPublished is not null)
        {
            var gate = SchemaRegistryEngine.CheckCompatibility(
                schemaJson, new[] { latestPublished.SchemaJson }, normalizedCompat);
            if (!gate.Compatible)
                throw new ArgumentException(
                    $"schema '{normalizedKey}' v{versions.Select(v => v.Version).DefaultIfEmpty(0).Max() + 1} " +
                    $"breaks {normalizedCompat} compatibility against v{latestPublished.Version}: " +
                    string.Join("; ", gate.Breaks));
        }

        var entity = new SchemaDefinitionEntity
        {
            SchemaKey = normalizedKey,
            Domain = normalizedDomain,
            SchemaJson = schemaJson,
            Compatibility = normalizedCompat,
            Version = versions.Select(v => v.Version).DefaultIfEmpty(0).Max() + 1,
            Status = draft ? "DRAFT" : "PUBLISHED",
            PublishedBy = actor
        };
        _db.Set<SchemaDefinitionEntity>().Add(entity);

        await _audit.LogAsync("SchemaRegistered", actor, $"COR-{Guid.NewGuid():N}",
            entityRef: entity.SchemaId.ToString(),
            newState: entity.Status,
            detailJson: JsonSerializer.Serialize(new
            {
                entity.SchemaKey, entity.Domain, entity.Version, entity.Compatibility, entity.Status
            }, JsonOpts), ct: ct);
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>
    /// Fetch a schema by key; version=null resolves the latest PUBLISHED row
    /// (falling back to the latest row of any status when only drafts exist).
    /// </summary>
    public async Task<SchemaDefinitionEntity?> GetAsync(
        string key, int? version = null, CancellationToken ct = default)
    {
        var normalizedKey = NormalizeKey(key);
        var q = _db.Set<SchemaDefinitionEntity>().Where(s => s.SchemaKey == normalizedKey);
        if (version.HasValue)
            return await q.FirstOrDefaultAsync(s => s.Version == version.Value, ct);

        return await q.Where(s => s.Status == "PUBLISHED")
                .OrderByDescending(s => s.Version).FirstOrDefaultAsync(ct)
            ?? await q.OrderByDescending(s => s.Version).FirstOrDefaultAsync(ct);
    }

    /// <summary>List schema rows, optionally narrowed to one domain.</summary>
    public async Task<List<SchemaDefinitionEntity>> ListAsync(
        string? domain = null, CancellationToken ct = default)
    {
        var normalized = domain is null ? null : NormalizeDomain(domain);
        return await _db.Set<SchemaDefinitionEntity>()
            .Where(s => normalized == null || s.Domain == normalized)
            .OrderBy(s => s.Domain).ThenBy(s => s.SchemaKey).ThenBy(s => s.Version)
            .ToListAsync(ct);
    }

    /// <summary>
    /// Validate a payload instance against a stored schema (latest PUBLISHED
    /// unless version is given). Fail closed: unknown key → KeyNotFoundException.
    /// </summary>
    public async Task<InstanceValidationResult> ValidateInstanceAsync(
        string key, string instanceJson, int? version = null, CancellationToken ct = default)
    {
        var schema = await GetAsync(key, version, ct)
            ?? throw new KeyNotFoundException(
                $"No schema registered for key '{NormalizeKey(key)}'" +
                (version.HasValue ? $" at version {version.Value}." : "."));
        var errors = SchemaRegistryEngine.ValidateInstance(instanceJson, schema.SchemaJson);
        return new InstanceValidationResult(schema.SchemaKey, schema.Version, errors.Count == 0, errors);
    }

    /// <summary>PUBLISHED → DEPRECATED. Immutable rows: only the status flag flips.</summary>
    public async Task<SchemaDefinitionEntity> DeprecateAsync(
        string key, int version, string actor, CancellationToken ct = default)
    {
        var normalizedKey = NormalizeKey(key);
        var entity = await _db.Set<SchemaDefinitionEntity>()
            .FirstOrDefaultAsync(s => s.SchemaKey == normalizedKey && s.Version == version, ct)
            ?? throw new KeyNotFoundException(
                $"No schema registered for key '{normalizedKey}' at version {version}.");

        if (entity.Status != "PUBLISHED")
            throw new InvalidOperationException(
                $"schema '{normalizedKey}' v{version} is {entity.Status} — only PUBLISHED schemas can be deprecated.");

        entity.Status = "DEPRECATED";
        await _audit.LogAsync("SchemaDeprecated", actor, $"COR-{Guid.NewGuid():N}",
            entityRef: entity.SchemaId.ToString(),
            previousState: "PUBLISHED", newState: "DEPRECATED",
            detailJson: JsonSerializer.Serialize(new
            {
                entity.SchemaKey, entity.Domain, entity.Version
            }, JsonOpts), ct: ct);
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>
    /// Idempotent upsert of the platform's canonical v1 schemas (authored in
    /// code below). Existing (key, v1) rows are refreshed only when the
    /// code-authored document has drifted; a second run is always a no-op.
    /// </summary>
    public async Task<CanonicalSeedResult> SeedCanonicalAsync(
        string actor, CancellationToken ct = default)
    {
        var canonical = CanonicalSchemas();
        var keys = canonical.Select(c => c.Key).ToList();
        var existing = await _db.Set<SchemaDefinitionEntity>()
            .Where(s => keys.Contains(s.SchemaKey) && s.Version == 1)
            .ToListAsync(ct);

        var added = 0; var updated = 0; var unchanged = 0;
        foreach (var c in canonical)
        {
            var row = existing.FirstOrDefault(s => s.SchemaKey == c.Key);
            if (row is null)
            {
                _db.Set<SchemaDefinitionEntity>().Add(new SchemaDefinitionEntity
                {
                    SchemaKey = c.Key,
                    Domain = c.Domain,
                    SchemaJson = c.SchemaJson,
                    Compatibility = c.Compatibility,
                    Version = 1,
                    Status = "PUBLISHED",
                    PublishedBy = actor
                });
                added++;
            }
            else if (row.SchemaJson != c.SchemaJson || row.Status != "PUBLISHED")
            {
                row.SchemaJson = c.SchemaJson;
                row.Compatibility = c.Compatibility;
                row.Status = "PUBLISHED";
                row.PublishedBy = actor;
                updated++;
            }
            else unchanged++;
        }

        await _audit.LogAsync("CanonicalSchemasSeeded", actor, $"COR-{Guid.NewGuid():N}",
            detailJson: JsonSerializer.Serialize(new { added, updated, unchanged, keys }, JsonOpts), ct: ct);
        await _db.SaveChangesAsync(ct);
        return new CanonicalSeedResult(added, updated, unchanged, keys);
    }

    // ---------- canonical schema documents (§52 — authored in code) ----------

    private sealed record CanonicalSchema(string Key, string Domain, string SchemaJson, string Compatibility);

    /// <summary>The platform-owned schema contracts, keyed by schema_key.</summary>
    public static IReadOnlyList<(string Key, string Domain)> CanonicalKeys =>
        CanonicalSchemas().Select(c => (c.Key, c.Domain)).ToList();

    private static List<CanonicalSchema> CanonicalSchemas() => new()
    {
        new("desired-state-manifest", "dsm", DesiredStateManifestSchema(), "backward"),
        new("observed-state-manifest", "osm", ObservedStateManifestSchema(), "backward"),
        new("onboarding-initiation", "onboarding", OnboardingInitiationSchema(), "backward"),
        new("event.lifecycle", "event", EventEnvelopeSchema(LifecycleEvents.All.OrderBy(e => e)), "backward"),
        new("event.dsm-generated", "event", EventEnvelopeSchema(new[] { "DSMGenerated" }), "backward"),
        new("event.tenant-activated", "event", EventEnvelopeSchema(new[] { "TenantActivated" }), "backward"),
        new("event.drift-detected", "event", EventEnvelopeSchema(new[] { "DriftDetected" }), "backward"),
        new("module-metadata", "module", ModuleMetadataSchema(), "backward"),
        new("capability-metadata", "capability", CapabilityMetadataSchema(), "backward"),
        new("template-metadata", "template", TemplateMetadataSchema(), "backward"),
        new("policy-metadata", "policy", PolicyMetadataSchema(), "backward"),
    };

    private static JsonObject StringProp() => new() { ["type"] = "string" };
    private static JsonObject ArrayProp() => new() { ["type"] = "array" };
    private static JsonObject BoolProp() => new() { ["type"] = "boolean" };
    private static JsonObject EnumProp(IEnumerable<string> values) => new()
    {
        ["type"] = "string",
        ["enum"] = new JsonArray(values.Select(v => (JsonNode?)JsonValue.Create(v)).ToArray())
    };
    private static JsonObject BagProp() => new() { ["type"] = "object", ["properties"] = new JsonObject() };
    private static JsonArray Required(params string[] names)
        => new(names.Select(n => (JsonNode?)JsonValue.Create(n)).ToArray());

    private static string DesiredStateManifestSchema() => new JsonObject
    {
        ["$schema"] = "korenet/v1",
        ["type"] = "object",
        ["required"] = Required("apiVersion", "kind", "metadata"),
        ["properties"] = new JsonObject
        {
            ["apiVersion"] = EnumProp(new[] { "korenet/v1" }),
            ["kind"] = EnumProp(new[] { "DesiredStateManifest" }),
            ["metadata"] = new JsonObject
            {
                ["type"] = "object",
                ["required"] = Required("manifestId", "onboardingId", "tenantId",
                    "correlationId", "templateId", "version", "hash"),
                ["properties"] = new JsonObject
                {
                    ["manifestId"] = StringProp(), ["onboardingId"] = StringProp(),
                    ["tenantId"] = StringProp(), ["koreId"] = StringProp(),
                    ["correlationId"] = StringProp(), ["templateId"] = StringProp(),
                    ["templateVersion"] = StringProp(), ["environment"] = StringProp(),
                    ["jurisdiction"] = StringProp(), ["version"] = StringProp(),
                    ["createdAt"] = StringProp(), ["hash"] = StringProp(),
                    ["previousHash"] = StringProp()
                }
            },
            ["identity"] = BagProp(),
            ["hierarchy"] = BagProp(),
            ["capabilities"] = ArrayProp(),
            ["modules"] = ArrayProp(),
            // ABSOLUTE DATABASE STANDARD — databases.engine locked to MSSQL (§1, §24).
            ["databases"] = new JsonObject
            {
                ["type"] = "object",
                ["required"] = Required("engine"),
                ["properties"] = new JsonObject
                {
                    ["engine"] = EnumProp(new[] { "MSSQL" }),
                    ["topology"] = StringProp(),
                    ["resources"] = ArrayProp()
                }
            },
            ["eventing"] = new JsonObject
            {
                ["type"] = "object",
                ["properties"] = new JsonObject
                {
                    ["serviceBus"] = ArrayProp(), ["eventGrid"] = ArrayProp(), ["eventHubs"] = ArrayProp()
                }
            },
            ["services"] = ArrayProp(), ["ledgers"] = ArrayProp(), ["vaults"] = ArrayProp(),
            ["agents"] = ArrayProp(), ["nodes"] = ArrayProp(), ["apis"] = ArrayProp(),
            ["connectors"] = ArrayProp(), ["roles"] = ArrayProp(), ["policies"] = ArrayProp(),
            ["compliance"] = ArrayProp(), ["riskControls"] = ArrayProp(), ["training"] = ArrayProp(),
            ["documents"] = ArrayProp(), ["credentials"] = ArrayProp(),
            ["infrastructure"] = ArrayProp(), ["security"] = ArrayProp(),
            ["observability"] = ArrayProp(), ["businessContinuity"] = ArrayProp(),
            ["activationCriteria"] = ArrayProp(), ["approvals"] = ArrayProp()
        }
    }.ToJsonString();

    private static string ObservedStateManifestSchema() => new JsonObject
    {
        ["$schema"] = "korenet/v1",
        ["type"] = "object",
        ["required"] = Required("apiVersion", "kind", "metadata"),
        ["properties"] = new JsonObject
        {
            ["apiVersion"] = EnumProp(new[] { "korenet/v1" }),
            ["kind"] = EnumProp(new[] { "ObservedStateManifest" }),
            ["metadata"] = BagProp(),
            ["modules"] = ArrayProp(),
            ["databases"] = new JsonObject
            {
                ["type"] = "object",
                ["required"] = Required("engine"),
                ["properties"] = new JsonObject
                {
                    ["engine"] = EnumProp(new[] { "MSSQL" }),
                    ["topology"] = StringProp(),
                    ["resources"] = ArrayProp()
                }
            },
            ["services"] = ArrayProp(), ["agents"] = ArrayProp(), ["nodes"] = ArrayProp(),
            ["apis"] = ArrayProp(), ["connectors"] = ArrayProp(), ["eventing"] = BagProp(),
            ["policies"] = ArrayProp(), ["credentials"] = ArrayProp(), ["health"] = BagProp()
        }
    }.ToJsonString();

    private static string OnboardingInitiationSchema() => new JsonObject
    {
        ["$schema"] = "korenet/v1",
        ["type"] = "object",
        ["required"] = Required("kind", "entityName"),
        ["properties"] = new JsonObject
        {
            ["kind"] = EnumProp(Enum.GetNames<OnboardingKind>()),
            ["subtype"] = StringProp(),
            ["entityName"] = StringProp(),
            ["jurisdiction"] = StringProp(),
            ["entryChannel"] = StringProp(),
            ["templateKey"] = StringProp(),
            ["payload"] = BagProp(),
            ["parentOnboardingId"] = StringProp(),
            ["idempotencyKey"] = StringProp()
        }
    }.ToJsonString();

    /// <summary>audit.lifecycle_events envelope (§51): eventType gated by the canonical catalogue.</summary>
    private static string EventEnvelopeSchema(IEnumerable<string> eventTypes) => new JsonObject
    {
        ["$schema"] = "korenet/v1",
        ["type"] = "object",
        ["required"] = Required("eventType"),
        ["properties"] = new JsonObject
        {
            ["eventType"] = EnumProp(eventTypes),
            ["onboardingId"] = StringProp(),
            ["tenantId"] = StringProp(),
            ["correlationId"] = StringProp(),
            ["occurredAt"] = StringProp(),
            ["payload"] = BagProp()
        }
    }.ToJsonString();

    private static string ModuleMetadataSchema() => new JsonObject
    {
        ["$schema"] = "korenet/v1",
        ["type"] = "object",
        ["required"] = Required("moduleKey", "name", "version"),
        ["properties"] = new JsonObject
        {
            ["moduleKey"] = StringProp(), ["name"] = StringProp(), ["version"] = StringProp(),
            ["category"] = StringProp(), ["owner"] = StringProp(), ["description"] = StringProp(),
            ["requiresMssql"] = BoolProp(),
            ["dependencies"] = ArrayProp(), ["optionalDependencies"] = ArrayProp(),
            ["incompatibleModules"] = ArrayProp(), ["apis"] = ArrayProp(),
            ["events"] = ArrayProp(), ["roles"] = ArrayProp(), ["infrastructure"] = ArrayProp(),
            ["entityKinds"] = EnumProp(Enum.GetNames<OnboardingKind>()),
            ["jurisdictions"] = ArrayProp(), ["securityLevel"] = StringProp(),
            ["compliance"] = ArrayProp(), ["training"] = ArrayProp(),
            ["maturity"] = EnumProp(new[] { "alpha", "beta", "stable", "ga" }),
            ["productionStatus"] = StringProp()
        }
    }.ToJsonString();

    private static string CapabilityMetadataSchema() => new JsonObject
    {
        ["$schema"] = "korenet/v1",
        ["type"] = "object",
        ["required"] = Required("capabilityKey", "name", "domain"),
        ["properties"] = new JsonObject
        {
            ["capabilityKey"] = StringProp(), ["name"] = StringProp(), ["domain"] = StringProp(),
            ["description"] = StringProp(), ["moduleKeys"] = ArrayProp(),
            ["maturity"] = EnumProp(new[] { "alpha", "beta", "stable", "ga" })
        }
    }.ToJsonString();

    private static string TemplateMetadataSchema() => new JsonObject
    {
        ["$schema"] = "korenet/v1",
        ["type"] = "object",
        ["required"] = Required("templateKey", "name"),
        ["properties"] = new JsonObject
        {
            ["templateKey"] = StringProp(), ["name"] = StringProp(), ["category"] = StringProp(),
            ["layer"] = StringProp(),
            ["entityKinds"] = ArrayProp(), ["capabilities"] = ArrayProp(),
            ["moduleOverrides"] = BagProp(),
            ["databaseTopology"] = EnumProp(new[] { "shared", "tenant_schema", "database_per_tenant", "dedicated" }),
            ["securityTier"] = StringProp(), ["approvalChain"] = ArrayProp(),
            ["training"] = BagProp(), ["definition"] = BagProp(),
            ["status"] = StringProp(), ["isGolden"] = BoolProp(), ["version"] = StringProp()
        }
    }.ToJsonString();

    private static string PolicyMetadataSchema() => new JsonObject
    {
        ["$schema"] = "korenet/v1",
        ["type"] = "object",
        ["required"] = Required("policyKey", "name", "phase", "rule"),
        ["properties"] = new JsonObject
        {
            ["policyKey"] = StringProp(), ["name"] = StringProp(), ["phase"] = StringProp(),
            ["rule"] = BagProp(),
            ["decision"] = EnumProp(new[] { "ALLOW", "DENY" }),
            ["reason"] = StringProp(),
            ["severity"] = EnumProp(new[] { "low", "medium", "high", "critical" }),
            ["enabled"] = BoolProp(), ["version"] = StringProp()
        }
    }.ToJsonString();

    // ---------- normalisation ----------

    private static string NormalizeKey(string key)
    {
        var k = (key ?? string.Empty).Trim().ToLowerInvariant();
        if (k.Length == 0 || k.Length > 128)
            throw new ArgumentException("schema key is required (max 128 chars).");
        return k;
    }

    private static string NormalizeDomain(string domain)
    {
        var d = (domain ?? string.Empty).Trim().ToLowerInvariant();
        if (!Domains.Contains(d))
            throw new ArgumentException(
                $"unknown schema domain '{domain}' — expected {string.Join('|', Domains.OrderBy(x => x))}");
        return d;
    }

    private static string NormalizeCompatibility(string compatibility)
    {
        var c = string.IsNullOrWhiteSpace(compatibility) ? "backward" : compatibility.Trim().ToLowerInvariant();
        if (!CompatibilityModes.Contains(c))
            throw new ArgumentException(
                $"unknown compatibility mode '{compatibility}' — expected backward|forward|full|none");
        return c;
    }
}
