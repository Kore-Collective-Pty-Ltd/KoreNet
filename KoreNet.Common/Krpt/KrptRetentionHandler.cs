using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptRetentionEvidence(
    SuppliedRetentionInput Input, string EvidenceReference, string SourceSystem);

public sealed record KrptRetentionAudit(
    string EventType, string CorrelationId, string? CausationId, DateTimeOffset TimestampUtc,
    string TriggerId, string KrptId, string Status, string? Detail)
{
    public string Source => "krpt.retention";
    public string Severity => Status is "INVALID_ENVELOPE" or "INVALID_EVIDENCE" or
        "INDETERMINATE" or "UNSUPPORTED_MODE" or "CANCELLED" or "LOGGING_FAILED" ? "MEDIUM" : "LOW";
}

public interface IKrptRetentionAuditSink
{
    Task PublishAsync(KrptRetentionAudit audit, CancellationToken ct);
}

public sealed class KrptRetentionHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.DATA.RETENTION";
    private readonly KrptRetentionEvidence _evidence;
    private readonly IKrptRetentionAuditSink _audit;
    private readonly ILogger<KrptRetentionHandler> _logger;

    public KrptRetentionHandler(KrptRetentionEvidence evidence,
        IKrptRetentionAuditSink audit, ILogger<KrptRetentionHandler> logger)
    {
        _evidence = evidence ?? throw new ArgumentNullException(nameof(evidence));
        _audit = audit ?? throw new ArgumentNullException(nameof(audit));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        try
        {
            ct.ThrowIfCancellationRequested();
            if (envelope.TriggerId != Id || envelope.Domain != "DATA" ||
                envelope.Kind != KrptKind.Policy || envelope.Risk != KrptRisk.Medium ||
                envelope.Authorization != KrptAuthorization.Service ||
                envelope.Boundary != KrptBoundary.InternalTruth ||
                envelope.AuditClassification != "REGULATED" || envelope.DataClassification != "RESTRICTED" ||
                envelope.Version != "1.0.0" || !Token(envelope.IdempotencyKey) ||
                !Token(envelope.KrptId) || !Token(envelope.CorrelationId) ||
                (envelope.CausationId is not null && !Token(envelope.CausationId)))
                return await RefuseAsync(envelope, "INVALID_ENVELOPE", KrptRefusalReason.EvidenceMismatch, ct);

            if (envelope.ExecutionMode != KrptExecutionMode.Validate)
                return await RefuseAsync(envelope, "UNSUPPORTED_MODE",
                    envelope.ExecutionMode == KrptExecutionMode.Observe
                        ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

            if (!ValidEvidence(envelope))
                return await RefuseAsync(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);

            await EmitAsync(envelope, "started", "VALIDATING_SUPPLIED_EVIDENCE", null, ct);
            ct.ThrowIfCancellationRequested();
            var assessment = SuppliedRetentionAssessment.Evaluate(_evidence.Input);
            var detail = JsonSerializer.Serialize(new
            {
                scope = "supplied-record-retention-assessment",
                provenance = "caller-supplied-unverified",
                status = assessment.Status,
                reason = assessment.Reason,
                eligibleUnderSuppliedInputs = assessment.Eligible,
                sourceAuthenticityVerified = false,
                sourceCompletenessVerified = false,
                policyTrustVerified = false,
                policyAdoptionVerified = false,
                policyApplicabilityVerified = false,
                tenantBindingVerified = false,
                evaluationTimeVerified = false,
                legalHoldVerified = false,
                immutableEvidenceVerified = false,
                fullAuthority = false,
                deletionAuthorized = false,
                deletionPerformed = false,
            });
            var determinate = assessment.Status is "INELIGIBLE" or "ELIGIBLE_UNDER_SUPPLIED_INPUTS";
            await EmitAsync(envelope, determinate ? "completed" : "refused", assessment.Status, detail, ct);
            ct.ThrowIfCancellationRequested();
            return determinate
                ? KrptDispatchResult.Ran(Id, envelope.CorrelationId) with { Detail = detail }
                : KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var auditTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, "cancelled", "CANCELLED", null, auditTimeout.Token)
                    .WaitAsync(auditTimeout.Token);
            }
            catch (OperationCanceledException) when (auditTimeout.IsCancellationRequested)
            {
                throw new OperationCanceledException("Retention cancellation audit delivery timed out.", ct);
            }
            throw new OperationCanceledException(ct);
        }
    }

    private bool ValidEvidence(KrptEnvelope envelope)
    {
        var input = _evidence.Input;
        return input is not null && Token(envelope.OrganizationId) && Token(envelope.EntityId) &&
            Token(envelope.SourceSystem) && Token(_evidence.SourceSystem) &&
            envelope.SourceSystem == _evidence.SourceSystem &&
            input.TenantId == envelope.OrganizationId && input.EntityId == envelope.EntityId &&
            Token(input.PolicyReference) && Token(_evidence.EvidenceReference) &&
            input.PolicyReference != _evidence.EvidenceReference &&
            envelope.PolicyReferences is { Count: 1 } && envelope.PolicyReferences[0] == input.PolicyReference &&
            envelope.EvidenceReferences is { Count: 1 } && envelope.EvidenceReferences[0] == _evidence.EvidenceReference &&
            envelope.CreatedAt != default && envelope.CreatedAt.Offset == TimeSpan.Zero &&
            input.EvaluationUtc is { } evaluation && evaluation != default &&
            evaluation.Offset == TimeSpan.Zero && evaluation <= envelope.CreatedAt;
    }

    private static bool Token(string? value)
    {
        if (value is null || value.Length is 0 or > SuppliedRetentionAssessment.MaximumReferenceLength ||
            char.IsWhiteSpace(value[0]) || char.IsWhiteSpace(value[^1]))
            return false;
        for (var index = 0; index < value.Length; index++)
        {
            var character = value[index];
            if (char.IsControl(character) || char.IsLowSurrogate(character)) return false;
            if (char.IsHighSurrogate(character) &&
                (++index >= value.Length || !char.IsLowSurrogate(value[index]))) return false;
        }
        return true;
    }

    private async Task<KrptDispatchResult> RefuseAsync(KrptEnvelope envelope, string status,
        KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "refused", status, null, ct);
        ct.ThrowIfCancellationRequested();
        return KrptDispatchResult.Refuse(Id, Token(envelope.CorrelationId) ? envelope.CorrelationId : "invalid",
            reason, status);
    }

    private async Task EmitAsync(KrptEnvelope envelope, string suffix, string status, string? detail,
        CancellationToken ct)
    {
        try
        {
            ct.ThrowIfCancellationRequested();
            var audit = new KrptRetentionAudit("krpt.retention." + suffix,
                Token(envelope.CorrelationId) ? envelope.CorrelationId : "invalid",
                Token(envelope.CausationId) ? envelope.CausationId : null,
                DateTimeOffset.UtcNow, Id, Token(envelope.KrptId) ? envelope.KrptId : "invalid", status, detail);
            var loggingFailed = false;
            try
            {
                _logger.LogInformation("{KrptRetentionAudit}", JsonSerializer.Serialize(audit));
            }
            catch (Exception)
            {
                loggingFailed = true;
                audit = audit with { EventType = "krpt.retention.failed", Status = "LOGGING_FAILED", Detail = null };
            }
            ct.ThrowIfCancellationRequested();
            await _audit.PublishAsync(audit, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
            if (loggingFailed) throw new InvalidOperationException("Retention logging failed.");
        }
        catch (OperationCanceledException)
        {
            throw new OperationCanceledException("Retention audit delivery was cancelled.", ct);
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Retention audit delivery failed.");
        }
    }
}