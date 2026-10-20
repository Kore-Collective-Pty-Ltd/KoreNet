using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Evidence Pack Generator (§58). Assembles a single immutable, hash-verified
/// artefact containing everything an onboarding produced: application, legal
/// identity, approvals, template resolution, blueprint, DSM, provisioning plan,
/// deployment/validation/training evidence, activation approval, latest OSM and
/// the audit-fabric references proving chain-of-custody. Packs are versioned
/// (max+1 per onboarding), content-hashed via <see cref="DsmHasher"/> and mirrored
/// into audit.generated_documents as doc_type=evidence_pack (§46/§47).
/// </summary>
public class EvidencePackService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly ObservedStateService _osm;
    private readonly RegistryQueryService _registry;
    private readonly DsmHasher _hasher;
    private readonly AuditFabric _audit;
    private readonly IConfiguration _config;

    public EvidencePackService(
        OnboardingDbContext db, OnboardingService onboarding, DsmService dsm,
        ObservedStateService osm, RegistryQueryService registry, DsmHasher hasher,
        AuditFabric audit, IConfiguration config)
    {
        _db = db; _onboarding = onboarding; _dsm = dsm; _osm = osm;
        _registry = registry; _hasher = hasher; _audit = audit; _config = config;
    }

    /// <summary>Result of <see cref="VerifyAsync"/> — tamper-evident recomputation.</summary>
    public record VerifyResult(Guid PackId, bool Valid, string Expected, string Actual);

    /// <summary>
    /// Assemble and persist the §58 evidence pack. Fail-closed: requires the
    /// onboarding to exist; every absent sub-artefact renders as null so the pack
    /// honestly reflects what was produced at generation time.
    /// </summary>
    public async Task<EvidencePackEntity> GenerateAsync(
        string onboardingId, string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var payload = JsonNode.Parse(app.PayloadJson) as JsonObject ?? new JsonObject();
        var dsm = await _dsm.CurrentAsync(app.OnboardingId, ct);
        var osm = await _osm.LatestOsmAsync(app.OnboardingId, ct);

        var plan = dsm is null ? null : await _db.ProvisioningPlans
            .Where(p => p.DsmId == dsm.DsmId)
            .OrderByDescending(p => p.CreatedAt).FirstOrDefaultAsync(ct);

        var submissionApprovals = await _db.Approvals
            .Where(a => a.OnboardingId == app.OnboardingId)
            .OrderBy(a => a.StageOrder).ThenBy(a => a.CreatedAt).ToListAsync(ct);
        var dsmApprovals = await _db.DsmApprovals
            .Where(a => _db.DesiredStateManifests
                .Where(d => d.OnboardingId == app.OnboardingId)
                .Select(d => d.DsmId).Contains(a.DsmId))
            .OrderBy(a => a.DsmId).ThenBy(a => a.StageOrder).ToListAsync(ct);
        var driftReports = await _db.DriftReports
            .Where(r => r.OnboardingId == app.OnboardingId)
            .OrderBy(r => r.CreatedAt).ToListAsync(ct);
        var auditEvents = await _db.AuditEvents
            .Where(e => e.OnboardingId == app.OnboardingId)
            .OrderBy(e => e.Id).ToListAsync(ct);

        var template = app.SelectedTemplateKey is null
            ? null
            : await _registry.GetTemplateAsync(app.SelectedTemplateKey, ct);

        var pack = new JsonObject
        {
            ["application"] = new JsonObject
            {
                ["applicationId"] = app.ApplicationId,
                ["onboardingId"] = app.OnboardingId,
                ["candidateTenantId"] = app.CandidateTenantId,
                ["koreId"] = app.KoreId,
                ["workflowId"] = app.WorkflowId,
                ["kind"] = app.Kind,
                ["subtype"] = app.Subtype,
                ["entityName"] = app.EntityName,
                ["jurisdiction"] = app.Jurisdiction,
                ["parentOnboardingId"] = app.ParentOnboardingId,
                ["entryChannel"] = app.EntryChannel,
                ["state"] = app.State,
                ["riskTier"] = app.RiskTier,
                ["owner"] = app.Owner,
                ["createdBy"] = app.CreatedBy,
                ["createdAt"] = app.CreatedAt.ToString("O"),
                ["submittedAt"] = app.SubmittedAt?.ToString("O"),
                ["activatedAt"] = app.ActivatedAt?.ToString("O")
            },
            // Legal identity is carried in the application payload (legalIdentity /
            // identity sub-document); falls back to the whole payload so nothing is lost.
            ["legalIdentity"] = Clone(payload["legalIdentity"]) ?? Clone(payload["identity"])
                ?? payload.DeepClone(),
            ["approvals"] = new JsonObject
            {
                ["submission"] = ToArray(submissionApprovals.Select(a => (JsonNode)new JsonObject
                {
                    ["approvalId"] = a.ApprovalId,
                    ["subject"] = a.Subject,
                    ["subjectRef"] = a.SubjectRef,
                    ["stage"] = a.Stage,
                    ["stageOrder"] = a.StageOrder,
                    ["mode"] = a.Mode,
                    ["approver"] = a.Approver,
                    ["decision"] = a.Decision,
                    ["reason"] = a.Reason,
                    ["signature"] = a.Signature,
                    ["decidedAt"] = a.DecidedAt?.ToString("O")
                })),
                ["dsm"] = ToArray(dsmApprovals.Select(a => (JsonNode)new JsonObject
                {
                    ["dsmId"] = a.DsmId,
                    ["stage"] = a.Stage,
                    ["stageOrder"] = a.StageOrder,
                    ["approver"] = a.Approver,
                    ["decision"] = a.Decision,
                    ["reason"] = a.Reason,
                    ["signature"] = a.Signature,
                    ["decidedAt"] = a.DecidedAt?.ToString("O")
                }))
            },
            ["template"] = new JsonObject
            {
                ["key"] = app.SelectedTemplateKey,
                ["version"] = template?.Version,
                ["status"] = template?.Status,
                ["databaseTopology"] = template?.DatabaseTopology
            },
            ["capabilities"] = Parse(app.CapabilitiesJson),
            ["modules"] = Parse(app.ModulesJson),
            ["blueprint"] = app.BlueprintJson is null ? null : Parse(app.BlueprintJson),
            ["dsm"] = dsm is null ? null : new JsonObject
            {
                ["dsmId"] = dsm.DsmId,
                ["manifestId"] = dsm.ManifestId,
                ["version"] = dsm.Version,
                ["sequence"] = dsm.Sequence,
                ["state"] = dsm.State,
                ["hash"] = dsm.Hash,
                ["previousHash"] = dsm.PreviousHash,
                ["templateKey"] = dsm.TemplateKey,
                ["approvedBy"] = dsm.ApprovedBy,
                ["approvedAt"] = dsm.ApprovedAt?.ToString("O"),
                ["signature"] = dsm.Signature,
                ["manifest"] = Parse(dsm.ManifestJson)
            },
            ["provisioningPlan"] = plan is null ? null : new JsonObject
            {
                ["planId"] = plan.PlanId,
                ["dsmId"] = plan.DsmId,
                ["state"] = plan.State,
                ["hash"] = plan.Hash,
                ["costClass"] = plan.CostClass,
                ["capacityClass"] = plan.CapacityClass,
                ["createdAt"] = plan.CreatedAt.ToString("O"),
                ["appliedAt"] = plan.AppliedAt?.ToString("O"),
                ["plan"] = Parse(plan.PlanJson),
                ["preflight"] = plan.PreflightJson is null ? null : Parse(plan.PreflightJson)
            },
            // Audit references for the provisioning/deployment leg of the lifecycle.
            ["deploymentEvidence"] = ToArray(auditEvents
                .Where(e => e.Action.StartsWith("Provisioning", StringComparison.Ordinal)
                            || e.Action.StartsWith("Dsm:", StringComparison.Ordinal)
                            || e.Action is "OSMIngested" or "DriftDetected" or "DriftResolved")
                .Select(e => (JsonNode)new JsonObject
                {
                    ["id"] = e.Id,
                    ["action"] = e.Action,
                    ["eventHash"] = e.EventHash,
                    ["occurredAt"] = e.OccurredAt.ToString("O"),
                    ["dsmId"] = e.DsmId,
                    ["osmId"] = e.OsmId
                })),
            ["validationEvidence"] = ToArray(driftReports.Select(r => (JsonNode)new JsonObject
            {
                ["reportId"] = r.ReportId,
                ["dsmId"] = r.DsmId,
                ["osmId"] = r.OsmId,
                ["state"] = r.State,
                ["findingCount"] = r.FindingCount,
                ["criticalCount"] = r.CriticalCount,
                ["createdAt"] = r.CreatedAt.ToString("O"),
                ["resolvedAt"] = r.ResolvedAt?.ToString("O"),
                ["findings"] = Parse(r.FindingsJson)
            })),
            ["trainingEvidence"] = Clone(payload["training"]) ?? new JsonObject(),
            ["activationApproval"] = new JsonObject
            {
                ["activatedAt"] = app.ActivatedAt?.ToString("O"),
                ["approvals"] = ToArray(submissionApprovals
                    .Where(a => a.Subject == "activation")
                    .Select(a => (JsonNode)new JsonObject
                    {
                        ["approvalId"] = a.ApprovalId,
                        ["stage"] = a.Stage,
                        ["approver"] = a.Approver,
                        ["decision"] = a.Decision,
                        ["decidedAt"] = a.DecidedAt?.ToString("O")
                    })),
                ["finalSubmissionApproval"] = submissionApprovals
                    .Where(a => a.Stage == "final" && a.Decision == "APPROVED")
                    .Select(a => (JsonNode)new JsonObject
                    {
                        ["approvalId"] = a.ApprovalId,
                        ["approver"] = a.Approver,
                        ["decidedAt"] = a.DecidedAt?.ToString("O"),
                        ["signature"] = a.Signature
                    }).FirstOrDefault()
            },
            ["osm"] = osm is null ? null : new JsonObject
            {
                ["osmId"] = osm.OsmId,
                ["hash"] = osm.Hash,
                ["source"] = osm.Source,
                ["environment"] = osm.Environment,
                ["observedAt"] = osm.ObservedAt.ToString("O"),
                ["observedAgainstDsmId"] = osm.ObservedAgainstDsmId,
                ["manifest"] = Parse(osm.ManifestJson)
            },
            // Chain-of-custody: every persisted audit event for this onboarding.
            ["auditReferences"] = ToArray(auditEvents.Select(e => (JsonNode)new JsonObject
            {
                ["id"] = e.Id,
                ["action"] = e.Action,
                ["actor"] = e.Actor,
                ["correlationId"] = e.CorrelationId,
                ["eventHash"] = e.EventHash,
                ["previousEventHash"] = e.PreviousEventHash,
                ["occurredAt"] = e.OccurredAt.ToString("O")
            })),
            ["generatedAt"] = DateTime.UtcNow.ToString("O"),
            ["correlationId"] = app.CorrelationId
        };

        var packJson = pack.ToJsonString();
        var hash = _hasher.HashJson(packJson);
        var version = (await _db.EvidencePacks
            .Where(p => p.OnboardingId == app.OnboardingId)
            .MaxAsync(p => (int?)p.Version, ct) ?? 0) + 1;

        var entity = new EvidencePackEntity
        {
            OnboardingId = app.OnboardingId,
            TenantId = app.CandidateTenantId,
            Version = version,
            PackJson = packJson,
            Hash = hash,
            GeneratedBy = actor
        };
        _db.EvidencePacks.Add(entity);

        // Mirror into the document factory store so evidence packs are addressable
        // through the same signed-document surface (§46/§47).
        var keyRef = DocumentSigning.ResolveKeyRef(_config);
        _db.Set<GeneratedDocumentEntity>().Add(new GeneratedDocumentEntity
        {
            OnboardingId = app.OnboardingId,
            TenantId = app.CandidateTenantId,
            DocType = "evidence_pack",
            Title = Truncate($"Evidence Pack v{version} — {app.EntityName}"),
            Format = "json",
            Content = packJson,
            Hash = hash,
            Signature = DocumentSigning.Sign(_hasher, hash, keyRef),
            Version = version,
            GeneratedBy = actor
        });

        await _audit.LogAsync("EvidencePackGenerated", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            dsmId: dsm?.DsmId, dsmVersion: dsm?.Version, dsmHash: dsm?.Hash, osmId: osm?.OsmId,
            detailJson: JsonSerializer.Serialize(new
            {
                packId = entity.PackId, version, hash,
                sections = pack.Select(kv => kv.Key).ToArray()
            }));
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    public Task<EvidencePackEntity?> GetAsync(Guid packId, CancellationToken ct = default)
        => _db.EvidencePacks.FirstOrDefaultAsync(p => p.PackId == packId, ct);

    public Task<List<EvidencePackEntity>> ListAsync(string onboardingId, CancellationToken ct = default)
        => _db.EvidencePacks
            .Where(p => p.OnboardingId == onboardingId || p.TenantId == onboardingId)
            .OrderByDescending(p => p.Version).ToListAsync(ct);

    public Task<EvidencePackEntity?> LatestAsync(string onboardingId, CancellationToken ct = default)
        => _db.EvidencePacks
            .Where(p => p.OnboardingId == onboardingId || p.TenantId == onboardingId)
            .OrderByDescending(p => p.Version).FirstOrDefaultAsync(ct);

    /// <summary>
    /// Recompute the canonical SHA-256 over the stored pack body and compare with
    /// the hash recorded at generation time — any post-hoc mutation of pack_json
    /// surfaces as valid=false (§47 tamper evidence).
    /// </summary>
    public async Task<VerifyResult> VerifyAsync(Guid packId, CancellationToken ct = default)
    {
        var pack = await GetAsync(packId, ct)
            ?? throw new KeyNotFoundException($"Evidence pack '{packId}' not found.");
        var actual = _hasher.HashJson(pack.PackJson);
        return new VerifyResult(packId, actual == pack.Hash, pack.Hash, actual);
    }

    private static JsonNode? Parse(string json) => JsonNode.Parse(json);

    private static JsonNode? Clone(JsonNode? node) => node?.DeepClone();

    private static JsonArray ToArray(IEnumerable<JsonNode> items)
    {
        var arr = new JsonArray();
        foreach (var item in items) arr.Add(item);
        return arr;
    }

    private static string Truncate(string s) => s.Length <= 256 ? s : s[..256];
}
