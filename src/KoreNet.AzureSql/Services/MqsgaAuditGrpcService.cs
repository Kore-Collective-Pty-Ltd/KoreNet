using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using Grpc.Core;
using KoreNet.AzureSql.Grpc;
using KoreNet.AzureSql.Mqsga;
using KoreNet.AzureSql.Omega;
using KoreNet.AzureSql.Security;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Mq = KoreNet.AzureSql.Entities.Mqsga;
using Om = KoreNet.AzureSql.Entities.Omega;

namespace KoreNet.AzureSql.Services;

/// <summary>
/// The Master Quantum Sovereign Global Audit boundary (directive §11).
/// </summary>
/// <remarks>
/// MQSGA reaches its own verdict over recorded evidence, reviews and findings —
/// it never re-runs the certification engine's answer. Independence is
/// structural: engagements and attestations are rejected where the auditor is
/// the implementer, and the C16 (Independent Audit) dimension is writable only
/// through <see cref="ConcludeMqsgaEngagement"/>. An adverse verdict raises a
/// critical drift signal so a certified capability suspends on re-evaluation.
/// </remarks>
public sealed class MqsgaAuditGrpcService : MqsgaAuditService.MqsgaAuditServiceBase
{
    private static readonly IReadOnlyList<string> CertifiedFamily =
        [Om.OmegaStatus.CertifiedProduction, Om.OmegaStatus.CertificationPending,
         Om.OmegaStatus.ProductionVerified];

    /// <summary>
    /// Default attestation validity when the auditor declares none — the same
    /// 90-day horizon the continuous worker uses for hard reassessment.
    /// </summary>
    private static readonly TimeSpan AttestationHorizon = TimeSpan.FromDays(90);

    private readonly KoreNetSqlDbContext _db;
    private readonly IMqsgaSigner _signer;
    private readonly ILogger<MqsgaAuditGrpcService> _logger;
    private readonly CertificationBoundarySecurity _security;

    public MqsgaAuditGrpcService(
        KoreNetSqlDbContext db, IMqsgaSigner signer, ILogger<MqsgaAuditGrpcService> logger,
        CertificationBoundarySecurity security)
    {
        _db = db;
        _signer = signer;
        _logger = logger;
        _security = security;
    }

    public override async Task<MqsgaEngagementResponse> OpenMqsgaEngagement(
        OpenMqsgaEngagementRequest request, ServerCallContext context)
    {
        var authenticatedCaller = _security.RequireRole(context, CertificationBoundaryRole.Auditor);
        var cap = await FindCapabilityAsync(request.CapabilityId, context);
        var auditor = Required(request.Auditor, "auditor");
        _security.RequireIdentityInRole(auditor, CertificationBoundaryRole.Auditor, "auditor");
        if (authenticatedCaller.IsAuthenticated
            && !string.Equals(auditor, authenticatedCaller.Identity, StringComparison.Ordinal))
        {
            throw new RpcException(new Status(StatusCode.PermissionDenied,
                "auditor must be the authenticated audit caller"));
        }
        if (string.Equals(auditor, cap.ImplementedBy, StringComparison.Ordinal))
        {
            throw Invalid(
                "auditor equals implemented_by — an audit that cannot be independent is refused");
        }

        var engagement = new Mq.MqsgaEngagement
        {
            EngagementId = $"MQSGAA-{Guid.NewGuid():N}".ToUpperInvariant()[..20],
            CapabilityPk = cap.CapabilityPk,
            Auditor = auditor,
            ImplementedBy = cap.ImplementedBy,
            Scope = Required(request.Scope, "scope"),
            Status = Mq.MqsgaEngagementStatus.Open,
            OpenedAt = DateTimeOffset.UtcNow,
            CorrelationId = CorrelationId(request.CorrelationId, context),
            Detail = Nullable(request.Detail),
        };
        _db.MqsgaEngagements.Add(engagement);
        await _db.SaveChangesAsync(context.CancellationToken);

        return new MqsgaEngagementResponse
        {
            EngagementPk = engagement.EngagementPk,
            EngagementId = engagement.EngagementId,
            Status = engagement.Status,
            Message = $"engagement opened over {cap.CapabilityId} by {auditor}",
        };
    }

    public override async Task<StatusResponse> SubmitMqsgaReview(
        SubmitMqsgaReviewRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.Auditor);
        var engagement = await FindEngagementAsync(request.EngagementId, context);
        RequireOpen(engagement);

        var outcome = Required(request.Outcome, "outcome");
        if (!Mq.MqsgaReviewOutcome.All.Contains(outcome))
        {
            throw Invalid($"outcome must be one of {string.Join(",", Mq.MqsgaReviewOutcome.All)}");
        }

        var evidence = await _db.OmegaEvidenceItems
            .FirstOrDefaultAsync(e => e.EvidencePk == request.EvidencePk
                                      && e.CapabilityPk == engagement.CapabilityPk,
                context.CancellationToken)
            ?? throw new RpcException(new Status(StatusCode.NotFound,
                $"evidence {request.EvidencePk} does not belong to this engagement's capability"));

        var reviewerSha = string.IsNullOrWhiteSpace(request.ReviewerSha256)
            ? null
            : RequireSha256(request.ReviewerSha256, "reviewer_sha256");

        var row = await _db.MqsgaEvidenceReviews
            .FirstOrDefaultAsync(r => r.EngagementPk == engagement.EngagementPk
                                      && r.EvidencePk == evidence.EvidencePk,
                context.CancellationToken);
        if (row is null)
        {
            row = new Mq.MqsgaEvidenceReview
            {
                EngagementPk = engagement.EngagementPk,
                EvidencePk = evidence.EvidencePk,
            };
            _db.MqsgaEvidenceReviews.Add(row);
        }

        row.Outcome = outcome;
        row.ReviewerSha256 = reviewerSha;
        row.Reviewer = engagement.Auditor;
        row.ReviewedAt = DateTimeOffset.UtcNow;
        row.CorrelationId = CorrelationId(request.CorrelationId, context);
        row.Detail = Nullable(request.Detail);

        engagement.Status = Mq.MqsgaEngagementStatus.InReview;
        await _db.SaveChangesAsync(context.CancellationToken);
        return Ok($"review {outcome} recorded for evidence {evidence.EvidencePk}");
    }

    public override async Task<MqsgaFindingResponse> RecordMqsgaFinding(
        RecordMqsgaFindingRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.Auditor);
        var engagement = await FindEngagementAsync(request.EngagementId, context);
        RequireOpen(engagement);

        var severity = Required(request.Severity, "severity");
        if (!Mq.MqsgaFindingSeverity.All.Contains(severity))
        {
            throw Invalid($"severity must be one of {string.Join(",", Mq.MqsgaFindingSeverity.All)}");
        }

        var finding = new Mq.MqsgaFinding
        {
            EngagementPk = engagement.EngagementPk,
            CapabilityPk = engagement.CapabilityPk,
            SubjectRef = Required(request.SubjectRef, "subject_ref"),
            Severity = severity,
            Status = Mq.MqsgaFindingStatus.Open,
            Title = Required(request.Title, "title"),
            Detail = Nullable(request.Detail),
            RaisedBy = engagement.Auditor,
            RaisedAt = DateTimeOffset.UtcNow,
            CorrelationId = CorrelationId(request.CorrelationId, context),
        };
        _db.MqsgaFindings.Add(finding);
        await _db.SaveChangesAsync(context.CancellationToken);

        return new MqsgaFindingResponse
        {
            FindingPk = finding.FindingPk,
            Message = $"finding {finding.FindingPk} ({severity}) recorded",
        };
    }

    public override async Task<StatusResponse> ResolveMqsgaFinding(
        ResolveMqsgaFindingRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.Assessor);
        var finding = await _db.MqsgaFindings
            .FirstOrDefaultAsync(f => f.FindingPk == request.FindingPk, context.CancellationToken)
            ?? throw new RpcException(new Status(StatusCode.NotFound,
                $"finding {request.FindingPk} not found"));

        var status = Required(request.Status, "status");
        if (status is not (Mq.MqsgaFindingStatus.Remediated
            or Mq.MqsgaFindingStatus.Waived or Mq.MqsgaFindingStatus.Acknowledged))
        {
            throw Invalid("status must be REMEDIATED, WAIVED or ACKNOWLEDGED");
        }

        finding.Status = status;
        finding.ResolvedAt = DateTimeOffset.UtcNow;
        finding.Resolution =
            $"{Required(request.ResolvedBy, "resolved_by")}: {request.Resolution}";
        await _db.SaveChangesAsync(context.CancellationToken);
        return Ok($"finding {finding.FindingPk} marked {status}");
    }

    public override async Task<MqsgaAttestationResponse> ConcludeMqsgaEngagement(
        ConcludeMqsgaEngagementRequest request, ServerCallContext context)
    {
        _security.RequireRole(context, CertificationBoundaryRole.Auditor);
        var engagement = await FindEngagementAsync(request.EngagementId, context);
        RequireOpen(engagement);

        var cap = await _db.OmegaCapabilities
            .FirstAsync(c => c.CapabilityPk == engagement.CapabilityPk, context.CancellationToken);
        var now = DateTimeOffset.UtcNow;
        var correlationId = CorrelationId(request.CorrelationId, context);

        var assessments = await _db.OmegaDimensionAssessments
            .Where(a => a.CapabilityPk == cap.CapabilityPk).ToListAsync(context.CancellationToken);
        var evidence = await _db.OmegaEvidenceItems
            .Where(e => e.CapabilityPk == cap.CapabilityPk && e.Valid).ToListAsync(context.CancellationToken);
        var reviews = await _db.MqsgaEvidenceReviews
            .Where(r => r.EngagementPk == engagement.EngagementPk).ToListAsync(context.CancellationToken);
        var openFindings = await _db.MqsgaFindings
            .Where(f => f.CapabilityPk == cap.CapabilityPk && f.Status == Mq.MqsgaFindingStatus.Open)
            .ToListAsync(context.CancellationToken);

        var result = MqsgaAuditEngine.Conclude(
            new MqsgaAuditEngine.AuditInput(cap, assessments, evidence, reviews, openFindings), now);

        var anchor = Nullable(request.AnchorReference);
        var package = MqsgaAuditEngine.CanonicalPackage(
            engagement.EngagementId, cap, result, reviews, openFindings,
            _signer.SignerId, anchor, now);
        var digest = Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(package))).ToLowerInvariant();

        var attestation = new Mq.MqsgaAttestation
        {
            EngagementPk = engagement.EngagementPk,
            CapabilityPk = cap.CapabilityPk,
            Verdict = result.Verdict,
            Auditor = engagement.Auditor,
            ImplementedBy = cap.ImplementedBy,
            Package = package,
            PackageSha256 = digest,
            Signature = _signer.Sign(digest),
            Algorithm = _signer.Algorithm,
            AnchorReference = anchor,
            IssuedAt = now,
            // An attestation without expiry is immortal assurance — the audit
            // verdict would underpin certification forever even as the audited
            // reality moves on (directive §8, §11). Undeclared validity defaults
            // to the certification reassessment horizon: inside it the engine
            // hard re-derives certified capabilities anyway, so the audit that
            // assures them must be refreshed on the same cadence.
            ExpiresAt = Instant(request.ExpiresAt, "expires_at") ?? now + AttestationHorizon,
            CorrelationId = correlationId,
            Detail = result.Reason,
        };
        _db.MqsgaAttestations.Add(attestation);
        engagement.Status = Mq.MqsgaEngagementStatus.Concluded;
        engagement.ConcludedAt = now;
        await _db.SaveChangesAsync(context.CancellationToken);

        // C16 is written here and nowhere else: the independent audit's verdict
        // IS the assessment. The attestation digest is the evidence root.
        var c16 = await _db.OmegaDimensionAssessments
            .FirstOrDefaultAsync(a => a.CapabilityPk == cap.CapabilityPk
                                      && a.Dimension == Om.OmegaDimension.IndependentAudit,
                context.CancellationToken);
        if (c16 is null)
        {
            c16 = new Om.OmegaDimensionAssessment
            {
                CapabilityPk = cap.CapabilityPk,
                Dimension = Om.OmegaDimension.IndependentAudit,
            };
            _db.OmegaDimensionAssessments.Add(c16);
        }
        c16.Outcome = result.Verdict switch
        {
            Mq.MqsgaVerdict.Assured => Om.OmegaOutcome.Pass,
            Mq.MqsgaVerdict.Adverse => Om.OmegaOutcome.Fail,
            _ => Om.OmegaOutcome.Blocked,
        };
        c16.EvidenceRootSha256 = digest;
        c16.EvaluatedBy = engagement.Auditor;
        c16.EvaluatedAt = now;
        c16.CorrelationId = correlationId;
        c16.Detail = $"MQSGA {result.Verdict}: {result.Reason}";

        // An adverse or disclaimed audit of a certified capability is a
        // critical audit-control failure — drift the certification, do not
        // leave it standing on a verdict that no longer holds.
        if (result.Verdict is Mq.MqsgaVerdict.Adverse or Mq.MqsgaVerdict.Disclaimed
            && CertifiedFamily.Contains(cap.CurrentStatus))
        {
            var open = await _db.OmegaDriftSignals.AnyAsync(
                d => d.CapabilityPk == cap.CapabilityPk
                     && d.SignalType == Om.OmegaDriftType.AuditControlFailure
                     && d.Source == $"mqsga:{attestation.AttestationPk}"
                     && d.ResolvedAt == null, context.CancellationToken);
            if (!open)
            {
                _db.OmegaDriftSignals.Add(new Om.OmegaDriftSignal
                {
                    CapabilityPk = cap.CapabilityPk,
                    SignalType = Om.OmegaDriftType.AuditControlFailure,
                    Severity = "CRITICAL",
                    Source = $"mqsga:{attestation.AttestationPk}",
                    DetectedAt = now,
                    CorrelationId = correlationId,
                    Detail = $"MQSGA verdict {result.Verdict}: {result.Reason}",
                });
            }
        }

        await _db.SaveChangesAsync(context.CancellationToken);

        var outcome = await new OmegaEvaluationRunner(_db).EvaluateAsync(
            cap, engagement.Auditor, correlationId, now, context.CancellationToken,
            nextEvaluationIn: OmegaCertificationGrpcService.RecertificationPeriod());

        _logger.LogInformation(
            "MQSGA engagement {EngagementId} concluded {Verdict} for {CapabilityId}; status={Status}",
            engagement.EngagementId, result.Verdict, cap.CapabilityId, outcome.DerivedStatus);

        return ToResponse(attestation, engagement,
            $"{result.Verdict}: {result.Reason}; derived status {outcome.DerivedStatus}");
    }

    public override async Task<MqsgaAttestationResponse> GetMqsgaAttestation(
        GetMqsgaAttestationRequest request, ServerCallContext context)
    {
        var cap = await FindCapabilityAsync(request.CapabilityId, context);
        var attestation = await _db.MqsgaAttestations
            .Where(a => a.CapabilityPk == cap.CapabilityPk)
            .OrderByDescending(a => a.IssuedAt)
            .Include(a => a.Engagement)
            .FirstOrDefaultAsync(context.CancellationToken);
        if (attestation is null)
        {
            return new MqsgaAttestationResponse { Message = "no attestation recorded" };
        }
        return ToResponse(attestation, attestation.Engagement, "ok");
    }

    public override async Task<MqsgaFindingListResponse> ListMqsgaFindings(
        ListMqsgaFindingsRequest request, ServerCallContext context)
    {
        var query = _db.MqsgaFindings.AsQueryable();
        if (!string.IsNullOrWhiteSpace(request.CapabilityId))
        {
            var cap = await FindCapabilityAsync(request.CapabilityId, context);
            query = query.Where(f => f.CapabilityPk == cap.CapabilityPk);
        }
        if (!string.IsNullOrWhiteSpace(request.Status))
        {
            if (!Mq.MqsgaFindingStatus.All.Contains(request.Status))
            {
                throw Invalid($"status must be one of {string.Join(",", Mq.MqsgaFindingStatus.All)}");
            }
            query = query.Where(f => f.Status == request.Status);
        }

        var items = await query.OrderByDescending(f => f.RaisedAt)
            .Take(500)
            .Include(f => f.Engagement)
            .ToListAsync(context.CancellationToken);
        var caps = await _db.OmegaCapabilities
            .ToDictionaryAsync(c => c.CapabilityPk, c => c.CapabilityId, context.CancellationToken);

        var response = new MqsgaFindingListResponse();
        foreach (var f in items)
        {
            response.Items.Add(new MqsgaFindingRow
            {
                FindingPk = f.FindingPk,
                EngagementId = f.Engagement.EngagementId,
                CapabilityId = caps.TryGetValue(f.CapabilityPk, out var id) ? id : string.Empty,
                SubjectRef = f.SubjectRef,
                Severity = f.Severity,
                Status = f.Status,
                Title = f.Title,
                RaisedBy = f.RaisedBy,
                RaisedAt = Text(f.RaisedAt),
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

    private async Task<Mq.MqsgaEngagement> FindEngagementAsync(string id, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(id))
        {
            throw Invalid("engagement_id is required");
        }
        return await _db.MqsgaEngagements
                   .FirstOrDefaultAsync(e => e.EngagementId == id, context.CancellationToken)
               ?? throw new RpcException(new Status(StatusCode.NotFound,
                   $"engagement '{id}' not found"));
    }

    private static void RequireOpen(Mq.MqsgaEngagement engagement)
    {
        if (engagement.Status == Mq.MqsgaEngagementStatus.Concluded)
        {
            throw Invalid($"engagement {engagement.EngagementId} is concluded — open a new one");
        }
    }

    private static MqsgaAttestationResponse ToResponse(
        Mq.MqsgaAttestation a, Mq.MqsgaEngagement engagement, string message) => new()
    {
        AttestationPk = a.AttestationPk,
        EngagementId = engagement.EngagementId,
        Verdict = a.Verdict,
        Package = a.Package,
        PackageSha256 = a.PackageSha256,
        Signature = a.Signature,
        Algorithm = a.Algorithm,
        Auditor = a.Auditor,
        AnchorReference = a.AnchorReference ?? string.Empty,
        IssuedAt = Text(a.IssuedAt),
        ExpiresAt = Text(a.ExpiresAt),
        C16Recorded = true,
        Message = message,
    };

    private static string RequireSha256(string value, string field)
    {
        if (value.Length != 64 || value.Any(c => !Uri.IsHexDigit(c)))
        {
            throw Invalid($"{field} must be a 64-character hex SHA-256 digest");
        }
        return value.ToLowerInvariant();
    }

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

    private static string CorrelationId(string? supplied, ServerCallContext context)
    {
        if (!string.IsNullOrWhiteSpace(supplied))
        {
            return supplied;
        }
        return context.RequestHeaders?
                   .FirstOrDefault(h => string.Equals(h.Key, "x-correlation-id",
                       StringComparison.OrdinalIgnoreCase))?.Value
               ?? Guid.NewGuid().ToString("N");
    }

    private static StatusResponse Ok(string message) =>
        new() { Success = true, Message = message };

    private static RpcException Invalid(string detail) =>
        new(new Status(StatusCode.InvalidArgument, detail));

    private static string Required(string value, string field) =>
        string.IsNullOrWhiteSpace(value)
            ? throw Invalid($"{field} is required")
            : value;

    private static string? Nullable(string? s) => string.IsNullOrWhiteSpace(s) ? null : s;

    private static string Text(DateTimeOffset? d) =>
        d?.ToString("O", CultureInfo.InvariantCulture) ?? string.Empty;
    private static string Text(DateTimeOffset d) =>
        d.ToString("O", CultureInfo.InvariantCulture);
}
