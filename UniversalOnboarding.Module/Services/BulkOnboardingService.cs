using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Bulk onboarding (§63) — mass initiation of users, beneficiaries, vendors,
/// branches and entities via the secure API or approved migration payloads.
/// Every record is validated against a per-kind required-field map and run
/// through the single onboarding engine (EntryChannel "bulk").
///
/// Replay safety: per-record IdempotencyKey = "{batchId}:{index}", so a
/// retried submission converges on the same onboarding IDs. A caller-supplied
/// batchId that already exists returns the original batch untouched.
/// </summary>
public class BulkOnboardingService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    /// <summary>Hard ceiling per batch — fail closed on oversized payloads.</summary>
    public const int MaxBatchSize = 5000;

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;

    public BulkOnboardingService(OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _audit = audit;
    }

    // ---------- per-kind required-field map ----------

    /// <summary>All fields in the group must be present (AND).</summary>
    private sealed record FieldGroup(params string[] Fields);

    /// <summary>Satisfied when at least one field group is fully present (OR of ANDs).</summary>
    private sealed record FieldRule(string Label, params FieldGroup[] AnyOf);

    /// <summary>
    /// Required-field map (§63). Every rule must be satisfied; inside a rule,
    /// one field group fully present is enough.
    ///   USER        displayName AND (email OR upn)
    ///   BENEFICIARY name AND (iban OR (account AND bic) OR wallet)
    ///   VENDOR      legalName AND jurisdiction
    ///   ENTITY      legalName AND entityType
    ///   TENANT      entityName
    ///   BRANCH      branchName OR name (branch rides the ENTITY engine kind)
    /// </summary>
    private static readonly Dictionary<string, FieldRule[]> RequiredFields =
        new(StringComparer.OrdinalIgnoreCase)
        {
            ["USER"] =
            [
                new FieldRule("displayName", new FieldGroup("displayName")),
                new FieldRule("email or upn", new FieldGroup("email"), new FieldGroup("upn")),
            ],
            ["BENEFICIARY"] =
            [
                new FieldRule("name", new FieldGroup("name")),
                new FieldRule("iban, or account+bic, or wallet",
                    new FieldGroup("iban"), new FieldGroup("account", "bic"), new FieldGroup("wallet")),
            ],
            ["VENDOR"] =
            [
                new FieldRule("legalName", new FieldGroup("legalName")),
                new FieldRule("jurisdiction", new FieldGroup("jurisdiction")),
            ],
            ["ENTITY"] =
            [
                new FieldRule("legalName", new FieldGroup("legalName")),
                new FieldRule("entityType", new FieldGroup("entityType")),
            ],
            ["TENANT"] =
            [
                new FieldRule("entityName", new FieldGroup("entityName")),
            ],
            ["BRANCH"] =
            [
                new FieldRule("branchName or name", new FieldGroup("branchName"), new FieldGroup("name")),
            ],
        };

    /// <summary>Fallback for any other valid OnboardingKind (BANK, COUNTRY, KINGDOM, …).</summary>
    private static readonly FieldRule[] DefaultRules =
    [
        new FieldRule("entityName or legalName", new FieldGroup("entityName"), new FieldGroup("legalName")),
    ];

    /// <summary>Plural/alias spellings accepted from migration payloads.</summary>
    private static readonly Dictionary<string, string> KindAliases = new(StringComparer.OrdinalIgnoreCase)
    {
        ["USERS"] = "USER", ["BENEFICIARIES"] = "BENEFICIARY", ["VENDORS"] = "VENDOR",
        ["ENTITIES"] = "ENTITY", ["TENANTS"] = "TENANT", ["BRANCHES"] = "BRANCH",
    };

    /// <summary>Property candidates used to derive the application EntityName per kind.</summary>
    private static readonly Dictionary<string, string[]> NameCandidates = new(StringComparer.OrdinalIgnoreCase)
    {
        ["USER"] = ["displayName", "name", "upn", "email"],
        ["BENEFICIARY"] = ["name", "legalName"],
        ["VENDOR"] = ["legalName", "name"],
        ["ENTITY"] = ["legalName", "entityName", "name"],
        ["TENANT"] = ["entityName", "name"],
        ["BRANCH"] = ["branchName", "name", "legalName"],
    };

    private static readonly string[] DefaultNameCandidates = ["entityName", "legalName", "name", "displayName"];

    // ---------- JSON bulk processing ----------

    /// <summary>
    /// Process a JSON bulk batch: persists a BulkBatchEntity, validates each
    /// record, initiates one onboarding per valid record, then writes
    /// per-record results + totals back onto the batch. Per-record failures
    /// never abort the batch — fail one, proceed with the rest.
    /// </summary>
    public async Task<BulkBatchEntity> ProcessAsync(
        string kind, List<JsonObject> records, string actor,
        string entryChannel = "bulk", Guid? batchId = null, CancellationToken ct = default)
    {
        var requestedKind = NormalizeKind(kind);
        var engineKind = requestedKind == "BRANCH" ? "ENTITY" : requestedKind;
        if (!Enum.TryParse<OnboardingKind>(engineKind, out _))
            throw new ArgumentException($"Unknown bulk onboarding kind '{kind}'.");
        if (records is null || records.Count == 0)
            throw new ArgumentException("Bulk batch requires at least one record.");
        if (records.Count > MaxBatchSize)
            throw new ArgumentException($"Bulk batch exceeds the {MaxBatchSize}-record limit ({records.Count}).");

        // Replay with a previously-used batch id → return the original batch as-is.
        if (batchId is { } requestedId)
        {
            var replay = await _db.Set<BulkBatchEntity>()
                .FirstOrDefaultAsync(b => b.BatchId == requestedId, ct);
            if (replay is not null) return replay;
        }

        var batch = new BulkBatchEntity
        {
            BatchId = batchId ?? Guid.NewGuid(),
            Kind = requestedKind,
            EntryChannel = string.IsNullOrWhiteSpace(entryChannel) ? "bulk" : entryChannel.Trim(),
            SubmittedBy = actor,
            CorrelationId = $"COR-{Guid.NewGuid():N}",
            Total = records.Count
        };
        _db.Set<BulkBatchEntity>().Add(batch);
        await _db.SaveChangesAsync(ct);

        var results = new JsonArray();
        var succeeded = 0;
        var failed = 0;

        for (var i = 0; i < records.Count; i++)
        {
            var record = records[i];
            var entry = new JsonObject { ["index"] = i };
            var error = ValidateRecord(requestedKind, record);

            if (error is not null)
            {
                failed++;
                entry["status"] = "failed";
                entry["error"] = error;
            }
            else
            {
                try
                {
                    var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
                        Kind: engineKind,
                        Subtype: Str(record, "subtype") ?? (requestedKind == "BRANCH" ? "branch" : null),
                        EntityName: EntityNameFor(requestedKind, record)!,
                        Jurisdiction: Str(record, "jurisdiction"),
                        EntryChannel: batch.EntryChannel,
                        TemplateKey: Str(record, "templateKey"),
                        Payload: record,
                        ParentOnboardingId: Str(record, "parentOnboardingId"),
                        IdempotencyKey: $"{batch.BatchId:N}:{i}",
                        Actor: actor), ct);
                    succeeded++;
                    entry["status"] = "succeeded";
                    entry["onboardingId"] = app.OnboardingId;
                }
                catch (Exception ex)
                {
                    failed++;
                    entry["status"] = "failed";
                    entry["error"] = ex.Message;
                }
            }
            results.Add(entry);
        }

        batch.Succeeded = succeeded;
        batch.Failed = failed;
        batch.ResultsJson = results.ToJsonString();
        batch.CompletedAt = DateTime.UtcNow;

        await _audit.LogAsync("BulkBatchProcessed", actor, batch.CorrelationId,
            entityRef: $"bulk_batch:{batch.BatchId}",
            detailJson: JsonSerializer.Serialize(new
            {
                batch.BatchId, kind = requestedKind, batch.EntryChannel,
                batch.Total, succeeded, failed
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return batch;
    }

    /// <summary>
    /// CSV bulk path: first row is the header; subsequent rows become
    /// JsonObject records that feed ProcessAsync. Minimal RFC 4180 handling —
    /// quoted fields, embedded commas/newlines, "" escapes. No external libs.
    /// </summary>
    public Task<BulkBatchEntity> ProcessCsvAsync(
        string kind, string csv, string actor, Guid? batchId = null, CancellationToken ct = default)
        => ProcessAsync(kind, ParseCsv(csv), actor, "bulk_csv", batchId, ct);

    public Task<BulkBatchEntity?> GetBatchAsync(Guid batchId, CancellationToken ct = default)
        => _db.Set<BulkBatchEntity>().FirstOrDefaultAsync(b => b.BatchId == batchId, ct);

    public Task<List<BulkBatchEntity>> ListBatchesAsync(
        string? kind = null, int take = 100, CancellationToken ct = default)
        => _db.Set<BulkBatchEntity>()
            .Where(b => kind == null || b.Kind == NormalizeKind(kind))
            .OrderByDescending(b => b.CreatedAt)
            .Take(Math.Clamp(take, 1, 500))
            .ToListAsync(ct);

    // ---------- validation ----------

    private static string NormalizeKind(string kind)
    {
        var k = (kind ?? string.Empty).Trim().ToUpperInvariant();
        if (KindAliases.TryGetValue(k, out var alias)) k = alias;
        return k;
    }

    /// <summary>Returns null when the record passes, else a human-readable error.</summary>
    private static string? ValidateRecord(string kind, JsonObject? record)
    {
        if (record is null) return "record is not a JSON object";

        var rules = RequiredFields.TryGetValue(kind, out var r) ? r : DefaultRules;
        var missing = rules
            .Where(rule => !rule.AnyOf.Any(g => g.Fields.All(f => HasField(record, f))))
            .Select(rule => rule.Label)
            .ToList();
        if (missing.Count > 0)
            return $"missing required field(s): {string.Join(", ", missing)}";
        if (EntityNameFor(kind, record) is null)
            return "record has no usable name field";
        return null;
    }

    private static string? EntityNameFor(string kind, JsonObject record)
    {
        var candidates = NameCandidates.TryGetValue(kind, out var c) ? c : DefaultNameCandidates;
        foreach (var name in candidates)
            if (Str(record, name) is { } value) return value;
        return null;
    }

    /// <summary>Case-insensitive field presence: non-null node, non-blank string.</summary>
    private static bool HasField(JsonObject record, string field) => Str(record, field) is not null;

    /// <summary>Case-insensitive string read. Non-string values are stringified.</summary>
    private static string? Str(JsonObject record, string field)
    {
        foreach (var kv in record)
        {
            if (!string.Equals(kv.Key, field, StringComparison.OrdinalIgnoreCase)) continue;
            var node = kv.Value;
            if (node is null) return null;
            if (node is JsonValue jv && jv.TryGetValue<string>(out var s))
                return string.IsNullOrWhiteSpace(s) ? null : s;
            return node.ToJsonString();
        }
        return null;
    }

    // ---------- minimal RFC 4180-ish CSV parsing ----------

    private static List<JsonObject> ParseCsv(string csv)
    {
        if (string.IsNullOrWhiteSpace(csv))
            throw new ArgumentException("CSV payload is empty.");

        var rows = new List<List<string>>();
        var field = new StringBuilder();
        var row = new List<string>();
        var inQuotes = false;
        var quoted = false;
        var started = false;

        void EndField()
        {
            row.Add(quoted ? field.ToString() : field.ToString().Trim());
            field.Clear(); quoted = false; started = false;
        }
        void EndRow() { EndField(); rows.Add(row); row = new List<string>(); }

        var i = csv[0] == '\uFEFF' ? 1 : 0; // strip BOM
        for (; i < csv.Length; i++)
        {
            var c = csv[i];
            if (inQuotes)
            {
                if (c == '"')
                {
                    if (i + 1 < csv.Length && csv[i + 1] == '"') { field.Append('"'); i++; }
                    else inQuotes = false;
                }
                else field.Append(c);
                continue;
            }
            if (c == '"' && field.Length == 0 && !started) { inQuotes = true; quoted = true; started = true; continue; }
            if (c == ',') { EndField(); continue; }
            if (c == '\r')
            {
                EndRow();
                if (i + 1 < csv.Length && csv[i + 1] == '\n') i++;
                continue;
            }
            if (c == '\n') { EndRow(); continue; }
            field.Append(c); started = true;
        }
        if (field.Length > 0 || started || row.Count > 0) { EndField(); rows.Add(row); }

        // Drop fully-empty rows (e.g. trailing newline), then require a header.
        var data = rows.Where(r => r.Any(cell => !string.IsNullOrWhiteSpace(cell))).ToList();
        if (data.Count == 0)
            throw new ArgumentException("CSV payload contains no header row.");

        var headers = data[0]
            .Select((h, idx) => string.IsNullOrWhiteSpace(h) ? $"column{idx}" : h.Trim())
            .ToList();

        var objects = new List<JsonObject>(data.Count - 1);
        foreach (var dataRow in data.Skip(1))
        {
            var obj = new JsonObject();
            for (var c = 0; c < headers.Count; c++)
                obj[headers[c]] = c < dataRow.Count ? dataRow[c] : null;
            objects.Add(obj);
        }
        return objects;
    }
}
