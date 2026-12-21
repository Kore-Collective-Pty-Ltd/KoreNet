using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Document Factory (§46) + Digital Signing (§47). Renders deterministic JSON and
/// markdown artefacts for each document type, content-hashes and signs them with a
/// Key-Vault-referenced key (reference only — never key material), and persists
/// immutable versioned rows to audit.generated_documents.
/// </summary>
public class DocumentFactoryService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    /// <summary>Document types this factory renders (evidence_pack is produced by EvidencePackService).</summary>
    public static readonly IReadOnlySet<string> DocTypes = new HashSet<string>(StringComparer.Ordinal)
    {
        "application_summary", "blueprint", "dsm_summary",
        "approval_record", "go_live_certificate", "acceptance_certificate"
    };

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly DsmHasher _hasher;
    private readonly AuditFabric _audit;
    private readonly IConfiguration _config;

    public DocumentFactoryService(
        OnboardingDbContext db, OnboardingService onboarding, DsmService dsm,
        DsmHasher hasher, AuditFabric audit, IConfiguration config)
    {
        _db = db; _onboarding = onboarding; _dsm = dsm;
        _hasher = hasher; _audit = audit; _config = config;
    }

    /// <summary>
    /// Render + sign + persist a document. One logical generation produces two
    /// rows — canonical json and rendered markdown — sharing a per-doc_type
    /// version (max+1). Fails closed on unknown doc types and missing prerequisites.
    /// </summary>
    public async Task<List<GeneratedDocumentEntity>> GenerateAsync(
        string onboardingId, string docType, string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var type = (docType ?? string.Empty).Trim().ToLowerInvariant();
        if (!DocTypes.Contains(type))
            throw new ArgumentException(
                $"Unknown doc_type '{docType}'. Supported: {string.Join(", ", DocTypes)}; " +
                "use POST api/onboarding/{id}/evidence-pack for evidence_pack.");

        var (title, document) = await RenderAsync(app, type, ct);
        var json = document.ToJsonString();
        var markdown = RenderMarkdown(type, title, document);

        var version = (await _db.Set<GeneratedDocumentEntity>()
            .Where(d => d.OnboardingId == app.OnboardingId && d.DocType == type)
            .MaxAsync(d => (int?)d.Version, ct) ?? 0) + 1;

        var keyRef = DocumentSigning.ResolveKeyRef(_config);
        var docs = new List<GeneratedDocumentEntity>(2);
        foreach (var (format, content) in new[] { ("json", json), ("markdown", markdown) })
        {
            var hash = format == "json"
                ? _hasher.HashJson(content)
                : DsmHasher.HashCanonical(content);
            var entity = new GeneratedDocumentEntity
            {
                OnboardingId = app.OnboardingId,
                TenantId = app.CandidateTenantId,
                DocType = type,
                Title = title,
                Format = format,
                Content = content,
                Hash = hash,
                Signature = DocumentSigning.Sign(_hasher, hash, keyRef),
                Version = version,
                GeneratedBy = actor
            };
            _db.Set<GeneratedDocumentEntity>().Add(entity);
            docs.Add(entity);
        }

        await _audit.LogAsync("DocumentGenerated", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, entityRef: $"doc:{type}@v{version}",
            detailJson: JsonSerializer.Serialize(new
            {
                docType = type, version,
                documents = docs.Select(d => new { d.DocumentId, d.Format, d.Hash })
            }));
        await _db.SaveChangesAsync(ct);
        return docs;
    }

    public Task<GeneratedDocumentEntity?> GetAsync(Guid documentId, CancellationToken ct = default)
        => _db.Set<GeneratedDocumentEntity>()
            .FirstOrDefaultAsync(d => d.DocumentId == documentId, ct);

    /// <summary>List generated documents for an onboarding (or tenant), optionally filtered by doc_type.</summary>
    public Task<List<GeneratedDocumentEntity>> ListAsync(
        string onboardingId, string? docType = null, CancellationToken ct = default)
        => _db.Set<GeneratedDocumentEntity>()
            .Where(d => d.OnboardingId == onboardingId || d.TenantId == onboardingId)
            .Where(d => docType == null || d.DocType == docType.ToLowerInvariant())
            .OrderBy(d => d.DocType).ThenByDescending(d => d.Version).ThenBy(d => d.Format)
            .ToListAsync(ct);

    // ---------- rendering ----------

    private async Task<(string Title, JsonObject Document)> RenderAsync(
        OnboardingApplicationEntity app, string type, CancellationToken ct)
    {
        var title = Truncate($"{TitleFor(type)} — {app.EntityName}");
        var doc = new JsonObject
        {
            ["documentType"] = type,
            ["title"] = title,
            ["generatedAt"] = DateTime.UtcNow.ToString("O"),
            ["onboardingId"] = app.OnboardingId,
            ["tenantId"] = app.CandidateTenantId,
            ["correlationId"] = app.CorrelationId
        };

        switch (type)
        {
            case "application_summary":
            {
                var payload = JsonNode.Parse(app.PayloadJson) as JsonObject ?? new JsonObject();
                doc["application"] = new JsonObject
                {
                    ["applicationId"] = app.ApplicationId,
                    ["kind"] = app.Kind,
                    ["subtype"] = app.Subtype,
                    ["entityName"] = app.EntityName,
                    ["jurisdiction"] = app.Jurisdiction,
                    ["entryChannel"] = app.EntryChannel,
                    ["state"] = app.State,
                    ["riskTier"] = app.RiskTier,
                    ["owner"] = app.Owner,
                    ["createdBy"] = app.CreatedBy,
                    ["createdAt"] = app.CreatedAt.ToString("O"),
                    ["submittedAt"] = app.SubmittedAt?.ToString("O"),
                    ["activatedAt"] = app.ActivatedAt?.ToString("O")
                };
                doc["legalIdentity"] = payload["legalIdentity"]?.DeepClone()
                    ?? payload["identity"]?.DeepClone() ?? payload.DeepClone();
                doc["template"] = app.SelectedTemplateKey;
                doc["capabilities"] = JsonNode.Parse(app.CapabilitiesJson);
                doc["modules"] = JsonNode.Parse(app.ModulesJson);
                break;
            }
            case "blueprint":
            {
                if (app.BlueprintJson is null)
                    throw new InvalidOperationException(
                        $"No blueprint generated for '{app.OnboardingId}' — generate the blueprint first (§23).");
                doc["blueprint"] = JsonNode.Parse(app.BlueprintJson);
                break;
            }
            case "dsm_summary":
            {
                var dsm = await _dsm.CurrentAsync(app.OnboardingId, ct)
                    ?? throw new InvalidOperationException(
                        $"No DSM for '{app.OnboardingId}' — generate the DSM first (§24).");
                var manifest = JsonNode.Parse(dsm.ManifestJson)!;
                doc["dsm"] = new JsonObject
                {
                    ["dsmId"] = dsm.DsmId,
                    ["manifestId"] = dsm.ManifestId,
                    ["version"] = dsm.Version,
                    ["sequence"] = dsm.Sequence,
                    ["state"] = dsm.State,
                    ["hash"] = dsm.Hash,
                    ["previousHash"] = dsm.PreviousHash,
                    ["templateKey"] = dsm.TemplateKey,
                    ["jurisdiction"] = dsm.Jurisdiction,
                    ["approvedBy"] = dsm.ApprovedBy,
                    ["approvedAt"] = dsm.ApprovedAt?.ToString("O"),
                    ["moduleCount"] = (manifest["modules"] as JsonArray)?.Count ?? 0,
                    ["databasesEngine"] = manifest["databases"]?["engine"]?.GetValue<string>(),
                    ["databasesTopology"] = manifest["databases"]?["topology"]?.GetValue<string>(),
                    ["modules"] = (manifest["modules"] as JsonArray)?
                        .Select(m => (JsonNode)new JsonObject
                        {
                            ["key"] = m?["key"]?.GetValue<string>(),
                            ["version"] = m?["version"]?.GetValue<string>()
                        }).ToArray() is { } mods ? new JsonArray(mods) : new JsonArray()
                };
                break;
            }
            case "approval_record":
            {
                var submission = await _db.Approvals
                    .Where(a => a.OnboardingId == app.OnboardingId)
                    .OrderBy(a => a.StageOrder).ThenBy(a => a.CreatedAt).ToListAsync(ct);
                var dsmApprovals = await _db.DsmApprovals
                    .Where(a => _db.DesiredStateManifests
                        .Where(d => d.OnboardingId == app.OnboardingId)
                        .Select(d => d.DsmId).Contains(a.DsmId))
                    .OrderBy(a => a.DsmId).ThenBy(a => a.StageOrder).ToListAsync(ct);
                doc["approvals"] = new JsonObject
                {
                    ["submission"] = new JsonArray(submission.Select(a => (JsonNode)new JsonObject
                    {
                        ["approvalId"] = a.ApprovalId,
                        ["subject"] = a.Subject,
                        ["stage"] = a.Stage,
                        ["approver"] = a.Approver,
                        ["decision"] = a.Decision,
                        ["reason"] = a.Reason,
                        ["signature"] = a.Signature,
                        ["decidedAt"] = a.DecidedAt?.ToString("O")
                    }).ToArray()),
                    ["dsm"] = new JsonArray(dsmApprovals.Select(a => (JsonNode)new JsonObject
                    {
                        ["dsmId"] = a.DsmId,
                        ["stage"] = a.Stage,
                        ["approver"] = a.Approver,
                        ["decision"] = a.Decision,
                        ["decidedAt"] = a.DecidedAt?.ToString("O")
                    }).ToArray())
                };
                break;
            }
            case "go_live_certificate":
            {
                if (app.ActivatedAt is null)
                    throw new InvalidOperationException(
                        $"Onboarding '{app.OnboardingId}' is not ACTIVE — no go-live certificate can be issued.");
                var dsm = await _dsm.CurrentAsync(app.OnboardingId, ct);
                doc["certificate"] = "GO_LIVE";
                doc["application"] = AppSummary(app);
                doc["dsm"] = dsm is null ? null : new JsonObject
                {
                    ["manifestId"] = dsm.ManifestId,
                    ["version"] = dsm.Version,
                    ["hash"] = dsm.Hash,
                    ["state"] = dsm.State
                };
                doc["activatedAt"] = app.ActivatedAt.Value.ToString("O");
                break;
            }
            case "acceptance_certificate":
            {
                var dsm = await _dsm.CurrentAsync(app.OnboardingId, ct);
                if (dsm?.ApprovedAt is null)
                    throw new InvalidOperationException(
                        $"No approved DSM for '{app.OnboardingId}' — acceptance requires an approved manifest.");
                doc["certificate"] = "ACCEPTANCE";
                doc["application"] = AppSummary(app);
                doc["dsm"] = new JsonObject
                {
                    ["manifestId"] = dsm.ManifestId,
                    ["version"] = dsm.Version,
                    ["hash"] = dsm.Hash,
                    ["state"] = dsm.State
                };
                doc["approvedAt"] = dsm.ApprovedAt.Value.ToString("O");
                doc["activatedAt"] = app.ActivatedAt?.ToString("O");
                break;
            }
        }
        return (title, doc);
    }

    private static JsonObject AppSummary(OnboardingApplicationEntity app) => new()
    {
        ["onboardingId"] = app.OnboardingId,
        ["koreId"] = app.KoreId,
        ["kind"] = app.Kind,
        ["subtype"] = app.Subtype,
        ["entityName"] = app.EntityName,
        ["jurisdiction"] = app.Jurisdiction,
        ["state"] = app.State
    };

    private static string TitleFor(string type) => type switch
    {
        "application_summary" => "Application Summary",
        "blueprint" => "Onboarding Blueprint",
        "dsm_summary" => "Desired State Manifest Summary",
        "approval_record" => "Approval Record",
        "go_live_certificate" => "Go-Live Certificate",
        "acceptance_certificate" => "Acceptance Certificate",
        _ => type
    };

    /// <summary>Deterministic markdown rendering of the canonical JSON document.</summary>
    private static string RenderMarkdown(string type, string title, JsonObject doc)
    {
        var sb = new StringBuilder();
        sb.Append("# ").AppendLine(title);
        sb.AppendLine();
        sb.Append("- **Document type:** ").AppendLine(type);
        sb.Append("- **Onboarding ID:** ").AppendLine(doc["onboardingId"]?.GetValue<string>());
        sb.Append("- **Tenant ID:** ").AppendLine(doc["tenantId"]?.GetValue<string>());
        sb.Append("- **Correlation ID:** ").AppendLine(doc["correlationId"]?.GetValue<string>());
        sb.Append("- **Generated at:** ").AppendLine(doc["generatedAt"]?.GetValue<string>());
        sb.AppendLine();

        switch (type)
        {
            case "application_summary":
            {
                var a = doc["application"] as JsonObject;
                sb.AppendLine("## Application");
                sb.AppendLine();
                sb.AppendLine("| Field | Value |");
                sb.AppendLine("|---|---|");
                foreach (var key in new[] { "applicationId", "kind", "subtype", "entityName",
                    "jurisdiction", "entryChannel", "state", "riskTier", "owner",
                    "createdAt", "submittedAt", "activatedAt" })
                    sb.Append("| ").Append(key).Append(" | ").Append(a?[key]?.ToJsonString().Trim('"')).AppendLine(" |");
                sb.AppendLine();
                sb.Append("**Template:** ").AppendLine(doc["template"]?.GetValue<string>() ?? "none");
                sb.AppendLine();
                sb.AppendLine("## Capabilities");
                foreach (var c in doc["capabilities"] as JsonArray ?? new JsonArray())
                    sb.Append("- ").AppendLine(c?.ToJsonString().Trim('"'));
                sb.AppendLine();
                sb.AppendLine("## Modules");
                foreach (var m in doc["modules"] as JsonArray ?? new JsonArray())
                    sb.Append("- ").AppendLine(m?.ToJsonString().Trim('"'));
                break;
            }
            case "blueprint":
            {
                var b = doc["blueprint"] as JsonObject;
                sb.Append("**Template:** ").AppendLine(b?["template"]?.GetValue<string>() ?? "none");
                sb.AppendLine();
                sb.AppendLine("## Capabilities");
                foreach (var c in b?["capabilities"] as JsonArray ?? new JsonArray())
                    sb.Append("- ").AppendLine(c?.ToJsonString().Trim('"'));
                sb.AppendLine();
                sb.AppendLine("## Modules");
                foreach (var m in b?["modules"] as JsonArray ?? new JsonArray())
                    sb.Append("- ").AppendLine(m?.ToJsonString().Trim('"'));
                break;
            }
            case "dsm_summary":
            {
                var d = doc["dsm"] as JsonObject;
                sb.AppendLine("## Manifest");
                sb.AppendLine();
                sb.AppendLine("| Field | Value |");
                sb.AppendLine("|---|---|");
                foreach (var key in new[] { "dsmId", "manifestId", "version", "sequence",
                    "state", "hash", "previousHash", "templateKey", "databasesEngine",
                    "databasesTopology", "moduleCount", "approvedBy", "approvedAt" })
                    sb.Append("| ").Append(key).Append(" | ").Append(d?[key]?.ToJsonString().Trim('"')).AppendLine(" |");
                sb.AppendLine();
                sb.AppendLine("## Modules");
                foreach (var m in d?["modules"] as JsonArray ?? new JsonArray())
                    sb.Append("- ").Append(m?["key"]?.GetValue<string>())
                        .Append(" @ ").AppendLine(m?["version"]?.GetValue<string>());
                break;
            }
            case "approval_record":
            {
                var approvals = doc["approvals"] as JsonObject;
                foreach (var (section, label) in new[] { ("submission", "Submission"), ("dsm", "DSM") })
                {
                    sb.Append("## ").Append(label).AppendLine(" approvals");
                    sb.AppendLine();
                    sb.AppendLine("| Stage | Approver | Decision | Decided at |");
                    sb.AppendLine("|---|---|---|---|");
                    foreach (var a in approvals?[section] as JsonArray ?? new JsonArray())
                        sb.Append("| ").Append(a?["stage"]?.GetValue<string>())
                            .Append(" | ").Append(a?["approver"]?.GetValue<string>())
                            .Append(" | ").Append(a?["decision"]?.GetValue<string>())
                            .Append(" | ").Append(a?["decidedAt"]?.GetValue<string>())
                            .AppendLine(" |");
                    sb.AppendLine();
                }
                break;
            }
            case "go_live_certificate":
            case "acceptance_certificate":
            {
                var a = doc["application"] as JsonObject;
                var d = doc["dsm"] as JsonObject;
                sb.Append("This certifies that **").Append(a?["entityName"]?.GetValue<string>())
                    .Append("** (KoreID `").Append(a?["koreId"]?.GetValue<string>()).AppendLine("`)")
                    .Append("has satisfied the KoreNet onboarding requirements for a ")
                    .Append(doc["certificate"]?.GetValue<string>() == "GO_LIVE" ? "go-live" : "acceptance")
                    .AppendLine(" certification under the Universal Onboarding Factory.")
                    .AppendLine();
                sb.AppendLine("| Field | Value |");
                sb.AppendLine("|---|---|");
                sb.Append("| Manifest | ").Append(d?["manifestId"]?.GetValue<string>()).AppendLine(" |");
                sb.Append("| Manifest version | ").Append(d?["version"]?.GetValue<string>()).AppendLine(" |");
                sb.Append("| Manifest hash | `").Append(d?["hash"]?.GetValue<string>()).AppendLine("` |");
                sb.Append("| Approved at | ").Append(doc["approvedAt"]?.GetValue<string>()).AppendLine(" |");
                sb.Append("| Activated at | ").Append(doc["activatedAt"]?.GetValue<string>()).AppendLine(" |");
                break;
            }
        }
        return sb.ToString();
    }

    private static string Truncate(string s) => s.Length <= 256 ? s : s[..256];
}
