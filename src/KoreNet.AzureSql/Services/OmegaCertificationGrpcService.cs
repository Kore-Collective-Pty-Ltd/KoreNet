using System.Globalization;
using System.Text.Json;
using Grpc.Core;
using KoreNet.AzureSql.Grpc;
using KoreNet.AzureSql.Omega;
using KoreNet.AzureSql.Security;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Ev = KoreNet.AzureSql.Entities.Evidence;
using Om = KoreNet.AzureSql.Entities.Omega;

namespace KoreNet.AzureSql.Services;

/// <summary>
/// The Omega 20/20 certification boundary (directive §2.4, §2.5, §5, §6).
/// </summary>
/// <remarks>
/// Status is derived, never assigned: there is deliberately no RPC that writes
/// <see cref="Om.OmegaStatus.CertifiedProduction"/>. The only path is
/// <see cref="RecordOmegaDecision"/> with an authorised signer whose identity
/// differs from the implementer — enforced here and by table constraint — and
/// even then only after gates G1–G7 have passed on evidence. Anything else is
/// intake (evidence, assessments, drift) or a read.
/// </remarks>
public sealed class OmegaCertificationGrpcService
    : OmegaCertificationService.OmegaCertificationServiceBase
{
    private readonly KoreNetSqlDbContext _db;
    private readonly IOmegaSealSigner _signer;
    private readonly ILogger<OmegaCertificationGrpcService> _logger;
    private readonly CertificationBoundarySecurity _security;

    public OmegaCertificationGrpcService(
        KoreNetSqlDbContext db,
        IOmegaSealSigner signer,
        ILogger<OmegaCertificationGrpcService> logger,
        CertificationBoundarySecurity security)
    {
        _db = db;
        _signer = signer;
        _logger = logger;
        _security = security;
    }

    // ---------- registry ----------

    public override async Task<OmegaCapabilityResponse> RegisterOmegaCapability(
        RegisterOmegaCapabilityRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.Assessor);
        var id = Required(request.CapabilityId, "capability_id");
        var name = Required(request.Name, "name");
        var scope = Required(request.Scope, "scope");
        if (!Om.OmegaScope.All.Contains(scope))
        {
            throw Invalid($"scope must be one of {string.Join(",", Om.OmegaScope.All)}");
        }

        var certScope = Required(request.CertificationScope, "certification_scope");
        var version = Required(request.Version, "version");
        var owner = Required(request.ImplementationOwner, "implementation_owner");
        var implementedBy = Required(request.ImplementedBy, "implemented_by");

        var sources = RequireJsonArray(request.SourceRepositories, "source_repositories");

        var existing = await _db.OmegaCapabilities
            .FirstOrDefaultAsync(c => c.CapabilityId == id, context.CancellationToken);

        var now = DateTimeOffset.UtcNow;
        var caller = ResolveCaller(context);
        var message = "registered";

        if (existing is null)
        {
            existing = new Om.OmegaCapability
            {
                CapabilityId = id,
                CurrentStatus = sources.Items.Length > 0
                    ? Om.OmegaStatus.Discovered
                    : Om.OmegaStatus.NotDiscovered,
                CreatedAt = now,
            };
            _db.OmegaCapabilities.Add(existing);
            _db.OmegaStatusHistories.Add(new Om.OmegaStatusHistory
            {
                Capability = existing,
                FromStatus = null,
                ToStatus = existing.CurrentStatus,
                Reason = "Registered through the certification boundary",
                Actor = caller,
                CorrelationId = CorrelationId(request, context),
                OccurredAt = now,
            });
        }
        else
        {
            message = "already registered — descriptive fields updated, status untouched";
        }

        existing.Name = name;
        existing.Scope = scope;
        existing.CertificationScope = certScope;
        existing.Version = version;
        existing.ImplementationOwner = owner;
        existing.ImplementedBy = implementedBy;
        existing.SourceRepositories = sources.Json;
        existing.ServiceDependencies = RequireJsonArray(request.ServiceDependencies, "service_dependencies").Json;
        existing.InfrastructureDependencies = RequireJsonArray(request.InfrastructureDependencies, "infrastructure_dependencies").Json;
        existing.ApiContracts = RequireJsonArray(request.ApiContracts, "api_contracts").Json;
        existing.EventContracts = RequireJsonArray(request.EventContracts, "event_contracts").Json;
        existing.DatabaseDependencies = RequireJsonArray(request.DatabaseDependencies, "database_dependencies").Json;
        existing.SecurityRequirements = RequireJsonArray(request.SecurityRequirements, "security_requirements").Json;
        existing.OperationalRequirements = RequireJsonArray(request.OperationalRequirements, "operational_requirements").Json;
        existing.RequiredTestSuites = RequireJsonArray(request.RequiredTestSuites, "required_test_suites").Json;
        existing.RequiredAuditControls = RequireJsonArray(request.RequiredAuditControls, "required_audit_controls").Json;
        existing.UpdatedAt = now;

        await _db.SaveChangesAsync(context.CancellationToken);
        return await BuildCapabilityResponseAsync(existing, message, context);
    }

    public override async Task<OmegaCapabilityResponse> GetOmegaCapability(
        GetOmegaCapabilityRequest request, ServerCallContext context)
    {
        var cap = await FindCapabilityAsync(request.CapabilityId, context);
        return await BuildCapabilityResponseAsync(cap, "ok", context);
    }

    public override async Task<OmegaMatrixResponse> GetOmegaMatrix(
        OmegaMatrixRequest request, ServerCallContext context)
    {
        var scope = string.IsNullOrWhiteSpace(request.Scope) ? Om.OmegaScope.Omega : request.Scope;
        var rows = await OmegaMatrixQuery.BuildAsync(_db, scope, context.CancellationToken);

        var response = new OmegaMatrixResponse { TotalCount = rows.Count };
        decimal qualitySum = 0;
        var qualityCount = 0;

        foreach (var row in rows)
        {
            response.Rows.Add(new OmegaMatrixRow
            {
                CapabilityId = row.CapabilityId,
                Name = row.Name,
                Version = row.Version,
                CurrentStatus = row.CurrentStatus,
                QualityScore = Text(row.QualityScore),
                DimensionsPassing = row.DimensionsPassing,
                GatesPassing = row.GatesPassing,
                OpenCriticalDrift = row.OpenCriticalDrift,
                OpenWorkItems = row.OpenWorkItems,
                LastEvaluatedAt = Text(row.LastEvaluatedAt),
                LatestAuditVerdict = row.LatestAuditVerdict ?? string.Empty,
                OpenAuditBlockers = row.OpenAuditBlockers,
            });

            if (row.CurrentStatus == Om.OmegaStatus.CertifiedProduction)
            {
                response.CertifiedCount++;
            }
            if (row.QualityScore is not null)
            {
                qualitySum += row.QualityScore.Value;
                qualityCount++;
            }
        }

        response.QualityScore = qualityCount > 0
            ? Text(Math.Round(qualitySum / qualityCount, 2))
            : string.Empty;
        return response;
    }

    // ---------- evidence + assessment intake ----------

    public override async Task<StatusResponse> SubmitOmegaEvidence(
        SubmitOmegaEvidenceRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.EvidenceProducer);
        var cap = await FindCapabilityAsync(request.CapabilityId, context);

        var type = Required(request.EvidenceType, "evidence_type");
        if (!Om.OmegaEvidenceType.All.Contains(type))
        {
            throw Invalid($"evidence_type must be one of {string.Join(",", Om.OmegaEvidenceType.All)}");
        }

        var dimension = string.IsNullOrWhiteSpace(request.Dimension) ? null : request.Dimension;
        if (dimension is not null && !Om.OmegaDimension.All.Contains(dimension))
        {
            throw Invalid($"dimension must be one of {string.Join(",", Om.OmegaDimension.All)}");
        }

        var provenance = Required(request.Provenance, "provenance");
        if (!Ev.EvidenceProvenance.All.Contains(provenance))
        {
            throw Invalid($"provenance must be one of {string.Join(",", Ev.EvidenceProvenance.All)}");
        }

        var sha256 = RequireSha256(request.Sha256, "sha256");
        var artefactPk = request.ArtefactPk > 0 ? request.ArtefactPk : (long?)null;
        var uri = string.IsNullOrWhiteSpace(request.Uri) ? null : request.Uri;
        if (artefactPk is null && uri is null)
        {
            throw Invalid("evidence must locate something: artefact_pk or uri is required");
        }

        if (artefactPk is not null)
        {
            // F04: when evidence claims to be backed by a stored artefact, the
            // artefact must actually exist and its recorded source hash must be
            // the digest the caller asserts. Anything else is an evidence item
            // pointing at nothing — or worse, at different bytes.
            var artefact = await _db.EvidenceArtefacts
                .FirstOrDefaultAsync(a => a.ArtefactPk == artefactPk.Value, context.CancellationToken);
            if (artefact is null)
            {
                throw Invalid(
                    $"artefact_pk {artefactPk} does not exist in the evidence store — " +
                    "evidence cannot commit to an artefact that was never ingested");
            }
            if (!string.Equals(artefact.SourceSha256, sha256, StringComparison.OrdinalIgnoreCase))
            {
                throw Invalid(
                    $"sha256 does not match artefact {artefactPk}'s recorded source hash " +
                    $"(artefact commits to {artefact.SourceSha256}) — the evidence must " +
                    "digest the same bytes as the artefact it cites");
            }
        }

        var issuedAt = RequireInstant(request.IssuedAt, "issued_at");

        if (cap.Scope == Om.OmegaScope.Abif)
        {
            // ABIF evidence must declare where it was observed. Free-form
            // scopes would let sandbox work masquerade as production (§14).
            if (request.Scope is not ("SANDBOX" or "PRODUCTION"))
            {
                throw Invalid("ABIF evidence scope must be SANDBOX or PRODUCTION");
            }
        }

        var scope = Required(request.Scope, "scope");
        var producer = Required(request.Producer, "producer");

        _db.OmegaEvidenceItems.Add(new Om.OmegaEvidenceItem
        {
            CapabilityPk = cap.CapabilityPk,
            EvidenceType = type,
            Dimension = dimension,
            Provenance = provenance,
            Sha256 = sha256,
            ArtefactPk = artefactPk,
            Uri = uri,
            Scope = scope,
            Producer = producer,
            Valid = true,
            RetentionPolicy = Required(request.RetentionPolicy, "retention_policy"),
            IssuedAt = issuedAt,
            // Evidence without a declared expiry can never decay — certification
            // would stand on it forever (directive §8). A producer that declares
            // nothing gets the retention class of its evidence, measured from
            // when the observation was made.
            ExpiresAt = OmegaEvidenceRetention.Resolve(
                type, scope, provenance, issuedAt, Instant(request.ExpiresAt, "expires_at")),
            RecordedAt = DateTimeOffset.UtcNow,
            CorrelationId = CorrelationId(request, context),
            Detail = Nullable(request.Detail),
        });

        await _db.SaveChangesAsync(context.CancellationToken);
        return Ok($"evidence recorded against {cap.CapabilityId}");
    }

    public override async Task<StatusResponse> RecordOmegaAssessment(
        RecordOmegaAssessmentRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.Assessor);
        var cap = await FindCapabilityAsync(request.CapabilityId, context);

        var dimension = Required(request.Dimension, "dimension");
        if (!Om.OmegaDimension.All.Contains(dimension))
        {
            throw Invalid($"dimension must be one of {string.Join(",", Om.OmegaDimension.All)}");
        }

        if (dimension == Om.OmegaDimension.IndependentAudit)
        {
            // C16 (Independent Audit, directive §4/§11) is written only by the
            // MQSGA conclusion path. Recording it here would let the assessed
            // party grade its own audit — the separation MQSGA exists for.
            throw Invalid(
                "C16 is reserved for MQSGA. Record it by concluding an engagement " +
                "through MqsgaAuditService.ConcludeMqsgaEngagement — never directly.");
        }

        var outcome = Required(request.Outcome, "outcome");
        if (!Om.OmegaOutcome.All.Contains(outcome))
        {
            throw Invalid($"outcome must be one of {string.Join(",", Om.OmegaOutcome.All)}");
        }

        string? evidenceRoot = null;
        if (outcome == Om.OmegaOutcome.Pass)
        {
            // A PASS over no evidence is precisely the failure this store exists to
            // block. The table constraint would also reject it; reject it here so
            // the caller gets a named error, not a database exception.
            evidenceRoot = RequireSha256(request.EvidenceRootSha256, "evidence_root_sha256");

            // F04: the committed root must be the root over the evidence that
            // actually exists — not any well-formed digest the caller asserts.
            // Recompute over the valid, unexpired evidence tagged to this
            // dimension. Capability-wide (dimension-null) evidence counts toward
            // every dimension: it makes no claim about one dimension specifically,
            // so it is evidence for all of them. Dimension-tagged evidence for a
            // DIFFERENT dimension never counts — a functional test result cannot
            // verify the security posture.
            var asAt = DateTimeOffset.UtcNow;
            var dimensionDigests = await _db.OmegaEvidenceItems
                .Where(e => e.CapabilityPk == cap.CapabilityPk && e.Valid
                            && (e.ExpiresAt == null || e.ExpiresAt > asAt)
                            && (e.Dimension == dimension || e.Dimension == null))
                .Select(e => e.Sha256)
                .ToListAsync(context.CancellationToken);
            var recomputed = OmegaEvidenceRoot.Compute(dimensionDigests);
            if (recomputed is null)
            {
                throw Invalid(
                    $"PASS on {dimension} has no valid, unexpired evidence tagged to that " +
                    "dimension (or capability-wide) — an asserted pass over nothing is " +
                    "exactly what this store exists to block");
            }
            if (!string.Equals(recomputed, evidenceRoot, StringComparison.Ordinal))
            {
                throw Invalid(
                    $"evidence_root_sha256 does not match the recomputed root over " +
                    $"{dimension}'s valid evidence (expected {recomputed}) — a PASS must " +
                    "commit to the evidence that exists, not to an arbitrary digest");
            }
        }
        else if (!string.IsNullOrWhiteSpace(request.EvidenceRootSha256))
        {
            evidenceRoot = RequireSha256(request.EvidenceRootSha256, "evidence_root_sha256");
        }

        var evaluatedBy = !string.IsNullOrWhiteSpace(request.EvaluatedBy)
            ? request.EvaluatedBy
            : ResolveCaller(context);

        if (cap.Scope == Om.OmegaScope.Abif && outcome == Om.OmegaOutcome.Pass
            && dimension is Om.OmegaDimension.ProductionDeployment
                or Om.OmegaDimension.RuntimeVerification)
        {
            // Directive §14, verbatim intent: a bank connector must not be
            // certified as live merely because an internal adapter or a
            // sandbox test succeeds. A PASS on the production dimensions
            // needs valid PRODUCTION-scoped evidence that did not originate
            // inside this system.
            var productionEvidence = await _db.OmegaEvidenceItems.AnyAsync(
                e => e.CapabilityPk == cap.CapabilityPk && e.Valid
                     && e.Scope == "PRODUCTION"
                     && e.Provenance != Ev.EvidenceProvenance.InternalGenerated,
                context.CancellationToken);
            if (!productionEvidence)
            {
                throw Invalid(
                    $"ABIF {dimension} PASS requires valid PRODUCTION-scoped evidence " +
                    "with non-internal provenance — sandbox or internally generated " +
                    "evidence cannot verify a live connector");
            }
        }

        var now = DateTimeOffset.UtcNow;
        var row = await _db.OmegaDimensionAssessments
            .FirstOrDefaultAsync(a => a.CapabilityPk == cap.CapabilityPk && a.Dimension == dimension,
                context.CancellationToken);
        if (row is null)
        {
            row = new Om.OmegaDimensionAssessment
            {
                CapabilityPk = cap.CapabilityPk,
                Dimension = dimension,
            };
            _db.OmegaDimensionAssessments.Add(row);
        }

        row.Outcome = outcome;
        row.EvidenceRootSha256 = evidenceRoot;
        row.EvaluatedBy = evaluatedBy;
        row.EvaluatedAt = now;
        row.CorrelationId = CorrelationId(request, context);
        row.Detail = Nullable(request.Detail);

        await _db.SaveChangesAsync(context.CancellationToken);
        return Ok($"assessment {dimension}={outcome} recorded against {cap.CapabilityId}");
    }

    // ---------- engine ----------

    public override async Task<OmegaEvaluationResponse> EvaluateOmegaCapability(
        EvaluateOmegaRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.Assessor);
        var cap = await FindCapabilityAsync(request.CapabilityId, context);
        var actor = !string.IsNullOrWhiteSpace(request.EvaluatedBy)
            ? request.EvaluatedBy
            : ResolveCaller(context);
        var now = DateTimeOffset.UtcNow;

        var result = await new OmegaEvaluationRunner(_db).EvaluateAsync(
            cap, actor, CorrelationId(request, context), now,
            context.CancellationToken, nextEvaluationIn: RecertificationPeriod());

        return BuildEvaluationResponse(cap, result, now);
    }

    public override async Task<OmegaEvaluationResponse> SubmitOmegaProbe(
        SubmitOmegaProbeRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.EvidenceProducer);
        var cap = await FindCapabilityAsync(request.CapabilityId, context);
        var digest = RequireSha256(request.EvidenceDigest, "evidence_digest");
        var issuedAt = RequireInstant(request.IssuedAt, "issued_at");
        var producer = Required(request.Producer, "producer");
        var now = DateTimeOffset.UtcNow;

        var result = await new OmegaProbeIngestion(_db).IngestAsync(cap,
            new OmegaProbeIngestion.ProbeInput(
                request.Operational,
                request.DataPoints.ToDictionary(kv => kv.Key, kv => kv.Value),
                request.Findings.ToList(),
                digest, producer, issuedAt,
                CorrelationId(request, context)),
            now, context.CancellationToken,
            nextEvaluationIn: RecertificationPeriod());

        return BuildEvaluationResponse(cap, result, now);
    }

    private static OmegaEvaluationResponse BuildEvaluationResponse(
        Om.OmegaCapability cap,
        OmegaEvaluationRunner.OmegaEvaluationOutcome result,
        DateTimeOffset now)
    {
        var response = new OmegaEvaluationResponse
        {
            CapabilityId = cap.CapabilityId,
            DerivedStatus = result.DerivedStatus,
            PreviousStatus = result.PreviousStatus,
            Reason = result.Reason,
            EvidenceRootSha256 = result.EvidenceRootSha256 ?? string.Empty,
            QualityScore = Text(result.QualityScore),
            DimensionsPassing = result.DimensionsPassing,
            GatesPassing = result.GatesPassing,
        };
        foreach (var g in result.Gates)
        {
            response.Gates.Add(new OmegaGateRow
            {
                Gate = g.Gate,
                Outcome = g.Outcome,
                EvidenceRootSha256 = g.EvidenceRootSha256 ?? string.Empty,
                EvaluatedAt = Text(now),
                Detail = g.Detail ?? string.Empty,
            });
        }
        response.FailedRequirements.Add(
            result.FailedRequirements.Select(f => $"{f.DimensionOrGate}: {f.Reason}"));
        return response;
    }

    // ---------- the authorised decision (Gate 8) ----------

    public override async Task<OmegaDecisionResponse> RecordOmegaDecision(
        RecordOmegaDecisionRequest request, ServerCallContext context)
    {
        var authenticatedCaller = _security.RequireRole(context, CertificationBoundaryRole.Certifier);
        var cap = await FindCapabilityAsync(request.CapabilityId, context);
        var decision = Required(request.Decision, "decision");
        if (!Om.OmegaDecision.All.Contains(decision))
        {
            throw Invalid($"decision must be one of {string.Join(",", Om.OmegaDecision.All)}");
        }

        var decidedBy = Required(request.DecidedBy, "decided_by");
        _security.RequireIdentityInRole(
            decidedBy, CertificationBoundaryRole.Certifier, "decided_by");
        if (authenticatedCaller.IsAuthenticated
            && !string.Equals(decidedBy, authenticatedCaller.Identity, StringComparison.Ordinal))
        {
            throw new RpcException(new Status(StatusCode.PermissionDenied,
                "decided_by must be the authenticated certifier caller"));
        }
        if (string.Equals(decidedBy, cap.ImplementedBy, StringComparison.Ordinal))
        {
            // §17: certification cannot be self-approved by the implementing
            // agent. Rejected here so the caller gets a named error; the table
            // constraint is the second wall.
            throw Invalid(
                $"decided_by equals implemented_by ('{decidedBy}') — a capability cannot certify itself");
        }

        var now = DateTimeOffset.UtcNow;
        var correlationId = CorrelationId(request, context);
        var caller = authenticatedCaller.Identity;

        long? sealPk = null;
        string? evidenceRoot;

        if (decision == Om.OmegaDecision.Certified)
        {
            var (result, gateOutcomes) = await EvaluateGatesAsync(
                cap, caller, now, correlationId, context);

            var firstFailed = result.Gates
                .Where(g => g.Gate != Om.OmegaGate.ProductionCertification)
                .FirstOrDefault(g => g.Outcome != Om.OmegaOutcome.Pass);
            if (firstFailed is not null)
            {
                return new OmegaDecisionResponse
                {
                    Success = false,
                    Message = $"CERTIFIED refused: mandatory gate {firstFailed.Gate} has not passed " +
                              $"({firstFailed.Detail}). A decision cannot outrun its evidence.",
                };
            }

            evidenceRoot = result.EvidenceRootSha256
                ?? throw new RpcException(new Status(StatusCode.FailedPrecondition,
                    "no evidence root exists — nothing to certify"));

            var seal = new OmegaSealService(_signer).Issue(
                cap, gateOutcomes, evidenceRoot, decision,
                Nullable(request.AnchorReference), now,
                Instant(request.ReassessmentDue, "reassessment_due"),
                correlationId);
            _db.OmegaSeals.Add(seal);
            await _db.SaveChangesAsync(context.CancellationToken);
            sealPk = seal.SealPk;
        }
        else
        {
            var root = OmegaEvidenceRoot.Compute(
                await _db.OmegaEvidenceItems
                    .Where(e => e.CapabilityPk == cap.CapabilityPk && e.Valid)
                    .Select(e => e.Sha256)
                    .ToListAsync(context.CancellationToken));
            evidenceRoot = root
                ?? throw new RpcException(new Status(StatusCode.FailedPrecondition,
                    "a decision with no evidence root commits to nothing"));
        }

        var record = new Om.OmegaCertificationRecord
        {
            CapabilityPk = cap.CapabilityPk,
            Decision = decision,
            DecidedBy = decidedBy,
            ImplementedBy = cap.ImplementedBy,
            EvidenceRootSha256 = evidenceRoot,
            SealPk = sealPk,
            ReassessmentDue = Instant(request.ReassessmentDue, "reassessment_due"),
            DecidedAt = now,
            CorrelationId = correlationId,
            Detail = Nullable(request.Detail),
        };
        _db.OmegaCertificationRecords.Add(record);
        await _db.SaveChangesAsync(context.CancellationToken);

        // The decision is now part of the recorded state the engine derives over.
        // Re-evaluate so status, gates and history reflect it — REVOKED lands as
        // CERTIFICATION_REVOKED, CERTIFIED as CERTIFIED_PRODUCTION once the seal
        // verifies.
        var runner = new OmegaEvaluationRunner(_db);

        if (decision is Om.OmegaDecision.Suspended or Om.OmegaDecision.Rejected)
        {
            // A signed operational decision, not an engine derivation: the record
            // stands and the status moves directly, with a history row naming it.
            var to = decision == Om.OmegaDecision.Suspended
                ? Om.OmegaStatus.CertificationSuspended
                : Om.OmegaStatus.Failed;
            _db.OmegaStatusHistories.Add(new Om.OmegaStatusHistory
            {
                CapabilityPk = cap.CapabilityPk,
                FromStatus = cap.CurrentStatus,
                ToStatus = to,
                Reason = $"{decision} decision recorded by {decidedBy}",
                Actor = caller,
                EvidenceRootSha256 = evidenceRoot,
                CorrelationId = correlationId,
                OccurredAt = now,
            });
            cap.CurrentStatus = to;
            cap.UpdatedAt = now;
            await _db.SaveChangesAsync(context.CancellationToken);
        }
        else
        {
            await runner.EvaluateAsync(
                cap, caller, correlationId, now, context.CancellationToken,
                nextEvaluationIn: RecertificationPeriod());
        }

        _logger.LogInformation(
            "omega decision {Decision} recorded for {CapabilityId} by {DecidedBy}; status={Status}",
            decision, cap.CapabilityId, decidedBy, cap.CurrentStatus);

        return new OmegaDecisionResponse
        {
            Success = true,
            Message = $"{decision} recorded; derived status {cap.CurrentStatus}",
            RecordPk = record.RecordPk,
            SealPk = sealPk ?? 0,
        };
    }

    public override async Task<OmegaSealResponse> GetOmegaSeal(
        GetOmegaSealRequest request, ServerCallContext context)
    {
        var cap = await FindCapabilityAsync(request.CapabilityId, context);
        var seal = await _db.OmegaSeals
            .Where(s => s.CapabilityPk == cap.CapabilityPk)
            .OrderByDescending(s => s.IssuedAt)
            .FirstOrDefaultAsync(context.CancellationToken);

        if (seal is null)
        {
            return new OmegaSealResponse { Message = "no seal issued for this capability" };
        }

        return new OmegaSealResponse
        {
            SealPk = seal.SealPk,
            Payload = seal.Payload,
            PayloadSha256 = seal.PayloadSha256,
            Signature = seal.Signature,
            Algorithm = seal.Algorithm,
            Signer = seal.Signer,
            AnchorReference = seal.AnchorReference ?? string.Empty,
            IssuedAt = Text(seal.IssuedAt),
            ExpiresAt = Text(seal.ExpiresAt),
            Message = "ok",
        };
    }

    // ---------- continuous certification ----------

    public override async Task<StatusResponse> ReportOmegaDrift(
        ReportOmegaDriftRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.EvidenceProducer);
        var cap = await FindCapabilityAsync(request.CapabilityId, context);

        var type = Required(request.SignalType, "signal_type");
        if (!Om.OmegaDriftType.All.Contains(type))
        {
            throw Invalid($"signal_type must be one of {string.Join(",", Om.OmegaDriftType.All)}");
        }

        var severity = Required(request.Severity, "severity");
        if (severity is not ("CRITICAL" or "HIGH" or "MEDIUM" or "LOW"))
        {
            throw Invalid("severity must be CRITICAL, HIGH, MEDIUM or LOW");
        }

        var now = DateTimeOffset.UtcNow;
        var correlationId = CorrelationId(request, context);
        var source = Required(request.Source, "source");

        // Drift intake is idempotent per open signal: a producer that re-reports
        // the same condition (a scan re-run, a watcher re-firing) must not stack
        // duplicate rows — the open signal already says the condition holds. The
        // detail is refreshed so the row reflects the latest observation.
        var existing = await _db.OmegaDriftSignals
            .FirstOrDefaultAsync(d => d.CapabilityPk == cap.CapabilityPk
                && d.SignalType == type && d.Source == source && d.ResolvedAt == null,
                context.CancellationToken);
        if (existing is not null)
        {
            var changed = false;
            if (existing.Severity != severity)
            {
                existing.Severity = severity;
                changed = true;
            }
            var detail = Nullable(request.Detail);
            if (detail is not null && detail != existing.Detail)
            {
                existing.Detail = detail;
                changed = true;
            }
            if (changed)
            {
                await _db.SaveChangesAsync(context.CancellationToken);
            }
            return Ok($"drift {type}/{severity} already open from {source}; refreshed, not duplicated");
        }

        _db.OmegaDriftSignals.Add(new Om.OmegaDriftSignal
        {
            CapabilityPk = cap.CapabilityPk,
            SignalType = type,
            Severity = severity,
            Source = source,
            DetectedAt = now,
            CorrelationId = correlationId,
            Detail = Nullable(request.Detail),
        });
        await _db.SaveChangesAsync(context.CancellationToken);

        // Drift is evaluated, not filed: a critical signal on a certified
        // capability suspends it in the same call (§8).
        var result = await new OmegaEvaluationRunner(_db).EvaluateAsync(
            cap, ResolveCaller(context), correlationId, now,
            context.CancellationToken, nextEvaluationIn: RecertificationPeriod());

        return Ok($"drift {type}/{severity} recorded; derived status {result.DerivedStatus}");
    }

    public override async Task<StatusResponse> ResolveOmegaDrift(
        ResolveOmegaDriftRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.EvidenceProducer);
        var cap = await FindCapabilityAsync(request.CapabilityId, context);
        var source = Required(request.Source, "source");
        var resolution = Required(request.Resolution, "resolution");

        // Only the producer that opened a signal may close it: the source is
        // the identity of the observing system, and another party resolving its
        // observations would be silent dismissal of drift nobody re-verified.
        // Self-probe and worker signals resolve through their own loops.
        var query = _db.OmegaDriftSignals
            .Where(d => d.CapabilityPk == cap.CapabilityPk
                        && d.Source == source
                        && d.ResolvedAt == null);
        if (!string.IsNullOrWhiteSpace(request.SignalType))
        {
            if (!Om.OmegaDriftType.All.Contains(request.SignalType))
            {
                throw Invalid($"signal_type must be one of {string.Join(",", Om.OmegaDriftType.All)}");
            }
            query = query.Where(d => d.SignalType == request.SignalType);
        }

        var open = await query.ToListAsync(context.CancellationToken);
        if (open.Count == 0)
        {
            return Ok($"no open drift from {source} on {cap.CapabilityId}");
        }

        var now = DateTimeOffset.UtcNow;
        foreach (var drift in open)
        {
            drift.ResolvedAt = now;
            drift.Resolution = resolution;
        }
        await _db.SaveChangesAsync(context.CancellationToken);

        // Resolution is evaluated too: closing the last blocking signal can
        // lift a suspension in the same call rather than at the next sweep.
        var result = await new OmegaEvaluationRunner(_db).EvaluateAsync(
            cap, ResolveCaller(context), CorrelationId(request, context), now,
            context.CancellationToken, nextEvaluationIn: RecertificationPeriod());

        return Ok($"resolved {open.Count} drift signal(s) from {source}; derived status {result.DerivedStatus}");
    }

    public override async Task<OmegaWorkItemListResponse> ListOmegaWorkItems(
        ListOmegaWorkItemsRequest request, ServerCallContext context)
    {
        var query = _db.OmegaRemediationWorkItems.AsQueryable();
        if (!string.IsNullOrWhiteSpace(request.CapabilityId))
        {
            var cap = await FindCapabilityAsync(request.CapabilityId, context);
            query = query.Where(w => w.CapabilityPk == cap.CapabilityPk);
        }
        if (!string.IsNullOrWhiteSpace(request.Status))
        {
            if (!Om.OmegaWorkItemStatus.All.Contains(request.Status))
            {
                throw Invalid($"status must be one of {string.Join(",", Om.OmegaWorkItemStatus.All)}");
            }
            query = query.Where(w => w.Status == request.Status);
        }

        var items = await query
            .OrderByDescending(w => w.CreatedAt)
            .Take(500)
            .ToListAsync(context.CancellationToken);

        var capabilityIds = await _db.OmegaCapabilities
            .ToDictionaryAsync(c => c.CapabilityPk, c => c.CapabilityId, context.CancellationToken);

        var response = new OmegaWorkItemListResponse();
        foreach (var w in items)
        {
            response.Items.Add(new Grpc.OmegaWorkItem
            {
                WorkItemPk = w.WorkItemPk,
                CapabilityId = capabilityIds.TryGetValue(w.CapabilityPk, out var id) ? id : string.Empty,
                FailureRef = w.FailureRef,
                Component = w.Component,
                RootCause = w.RootCause ?? string.Empty,
                Status = w.Status,
                Assignee = w.Assignee ?? string.Empty,
                CreatedAt = Text(w.CreatedAt),
            });
        }
        return response;
    }

    // ---------- helpers ----------

    private async Task<Om.OmegaCapability> FindCapabilityAsync(string id, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(id))
        {
            throw Invalid("capability_id is required");
        }
        return await _db.OmegaCapabilities
                   .FirstOrDefaultAsync(c => c.CapabilityId == id, context.CancellationToken)
               ?? throw new RpcException(new Status(StatusCode.NotFound,
                   $"capability '{id}' is not registered"));
    }

    private async Task<(OmegaEvaluationRunner.OmegaEvaluationOutcome, Dictionary<string, string>)>
        EvaluateGatesAsync(
            Om.OmegaCapability cap, string actor, DateTimeOffset now,
            string correlationId, ServerCallContext context)
    {
        var result = await new OmegaEvaluationRunner(_db).EvaluateAsync(
            cap, actor, correlationId, now, context.CancellationToken,
            nextEvaluationIn: RecertificationPeriod());

        return (result, result.Gates.ToDictionary(g => g.Gate, g => g.Outcome));
    }

    private async Task<OmegaCapabilityResponse> BuildCapabilityResponseAsync(
        Om.OmegaCapability cap, string message, ServerCallContext context)
    {
        var assessments = await _db.OmegaDimensionAssessments
            .Where(a => a.CapabilityPk == cap.CapabilityPk)
            .ToListAsync(context.CancellationToken);
        var gates = await _db.OmegaGateResults
            .Where(g => g.CapabilityPk == cap.CapabilityPk)
            .ToListAsync(context.CancellationToken);

        var response = new OmegaCapabilityResponse
        {
            CapabilityId = cap.CapabilityId,
            Name = cap.Name,
            Scope = cap.Scope,
            CertificationScope = cap.CertificationScope,
            Version = cap.Version,
            ImplementationOwner = cap.ImplementationOwner,
            CurrentStatus = cap.CurrentStatus,
            QualityScore = Text(cap.QualityScore),
            DimensionsPassing = cap.DimensionsPassing,
            GatesPassing = cap.GatesPassing,
            LastEvaluatedAt = Text(cap.LastEvaluatedAt),
            NextEvaluationDue = Text(cap.NextEvaluationDue),
            Message = message,
        };
        foreach (var a in assessments.OrderBy(a => a.Dimension))
        {
            response.Assessments.Add(new OmegaAssessmentRow
            {
                Dimension = a.Dimension,
                Outcome = a.Outcome,
                EvidenceRootSha256 = a.EvidenceRootSha256 ?? string.Empty,
                EvaluatedAt = Text(a.EvaluatedAt),
                Detail = a.Detail ?? string.Empty,
            });
        }
        foreach (var g in gates.OrderBy(g => g.Gate))
        {
            response.Gates.Add(new OmegaGateRow
            {
                Gate = g.Gate,
                Outcome = g.Outcome,
                EvidenceRootSha256 = g.EvidenceRootSha256 ?? string.Empty,
                EvaluatedAt = Text(g.EvaluatedAt),
                Detail = g.Detail ?? string.Empty,
            });
        }
        return response;
    }

    internal static TimeSpan RecertificationPeriod() =>
        int.TryParse(Environment.GetEnvironmentVariable("OMEGA_RECERTIFICATION_SECONDS"), out var s) && s > 0
            ? TimeSpan.FromSeconds(s)
            : TimeSpan.FromHours(24);

    private static (string[] Items, string Json) RequireJsonArray(string value, string field)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return ([], "[]");
        }
        try
        {
            var items = JsonSerializer.Deserialize<List<string>>(value);
            if (items is null || items.Any(i => i is null))
            {
                throw Invalid($"{field} must be a JSON array of strings");
            }
            return (items.ToArray(), JsonSerializer.Serialize(items));
        }
        catch (JsonException)
        {
            throw Invalid($"{field} must be a JSON array of strings");
        }
    }

    private static string RequireSha256(string value, string field)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length != 64
            || value.Any(c => !Uri.IsHexDigit(c)))
        {
            throw Invalid($"{field} must be a 64-character hex SHA-256 digest");
        }
        return value.ToLowerInvariant();
    }

    private static DateTimeOffset RequireInstant(string value, string field) =>
        Instant(value, field)
        ?? throw Invalid($"{field} must be an ISO-8601 timestamp, got '{value}'");

    private static DateTimeOffset? Instant(string value, string field)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return null;
        }
        if (DateTimeOffset.TryParse(value, CultureInfo.InvariantCulture,
                DateTimeStyles.RoundtripKind, out var d))
        {
            return d;
        }
        throw Invalid($"{field} must be an ISO-8601 timestamp, got '{value}'");
    }

    private static string CorrelationId(dynamic request, ServerCallContext context)
    {
        string? supplied = request.CorrelationId;
        if (!string.IsNullOrWhiteSpace(supplied))
        {
            return supplied;
        }
        return context.RequestHeaders?
                   .FirstOrDefault(h => string.Equals(h.Key, "x-correlation-id",
                       StringComparison.OrdinalIgnoreCase))?.Value
               ?? Guid.NewGuid().ToString("N");
    }

    private string ResolveCaller(ServerCallContext context) =>
        _security.ResolveCaller(context).Identity;

    private static StatusResponse Ok(string message) =>
        new() { Success = true, Message = message };

    private static RpcException Invalid(string detail) =>
        new(new Status(StatusCode.InvalidArgument, detail));

    private static string Required(string value, string field) =>
        string.IsNullOrWhiteSpace(value)
            ? throw Invalid($"{field} is required")
            : value;

    private static string? Nullable(string? s) => string.IsNullOrWhiteSpace(s) ? null : s;

    private static string Text(decimal? d) =>
        d?.ToString(CultureInfo.InvariantCulture) ?? string.Empty;
    private static string Text(decimal d) => d.ToString(CultureInfo.InvariantCulture);
    private static string Text(DateTimeOffset? d) =>
        d?.ToString("O", CultureInfo.InvariantCulture) ?? string.Empty;
    private static string Text(DateTimeOffset d) =>
        d.ToString("O", CultureInfo.InvariantCulture);
}
