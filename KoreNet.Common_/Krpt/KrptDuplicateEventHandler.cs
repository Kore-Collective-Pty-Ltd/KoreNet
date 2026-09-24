using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptDuplicateEventEvidence(
    string TenantId, string EntityId, string SourceSystem, string EvidenceReference,
    DateTimeOffset CapturedAtUtc, IReadOnlyList<SuppliedEventDigest> Observations);

public sealed record KrptDuplicateEventAudit(
    string EventType, string CorrelationId, string? CausationId, DateTimeOffset TimestampUtc,
    string TriggerId, string Status)
{
    public string Source => "krpt.security.duplicate-event";
    public string Severity => EventType.EndsWith(".started", StringComparison.Ordinal) ? "INFO" : "HIGH";
}

public interface IKrptDuplicateEventAuditSink
{
    Task PublishAsync(KrptDuplicateEventAudit audit, CancellationToken ct);
}

public sealed class KrptDuplicateEventHandler(
    KrptDuplicateEventEvidence evidence, IKrptDuplicateEventAuditSink audit,
    ILogger<KrptDuplicateEventHandler> logger) : IKrptTriggerHandler
{
    public const string Id = "KRPT.SECURITY.DUPLICATE_EVENT";
    private readonly KrptDuplicateEventEvidence _evidence = evidence ?? throw new ArgumentNullException(nameof(evidence));
    private readonly IKrptDuplicateEventAuditSink _audit = audit ?? throw new ArgumentNullException(nameof(audit));
    private readonly ILogger<KrptDuplicateEventHandler> _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        try
        {
            ct.ThrowIfCancellationRequested();
            if (envelope.TriggerId != Id || envelope.Domain != "SECURITY" || envelope.Kind != KrptKind.Alert ||
                envelope.Risk != KrptRisk.Medium || envelope.Authorization != KrptAuthorization.Service ||
                envelope.Boundary != KrptBoundary.InternalTruth || envelope.Version != "1.0.0" ||
                envelope.AuditClassification != "SECURITY" || envelope.DataClassification != "RESTRICTED" ||
                !Token(envelope.CorrelationId) || !Token(envelope.CausationId) || !Token(envelope.KrptId) ||
                !Token(envelope.IdempotencyKey))
                return await RefuseAsync(envelope, "INVALID_ENVELOPE", KrptRefusalReason.EvidenceMismatch, ct);
            if (envelope.ExecutionMode != KrptExecutionMode.Validate)
                return await RefuseAsync(envelope, "UNSUPPORTED_MODE", envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

            SuppliedEventDuplicateSnapshot snapshot;
            try
            {
                if (!Token(_evidence.TenantId) || !Token(_evidence.EntityId) || !Token(_evidence.SourceSystem) ||
                    !Token(_evidence.EvidenceReference) || envelope.OrganizationId != _evidence.TenantId ||
                    envelope.EntityId != _evidence.EntityId || envelope.SourceSystem != _evidence.SourceSystem ||
                    envelope.EvidenceReferences is not { Count: 1 } || envelope.EvidenceReferences[0] != _evidence.EvidenceReference ||
                    envelope.CreatedAt == default || envelope.CreatedAt.Offset != TimeSpan.Zero ||
                    envelope.CreatedAt > DateTimeOffset.UtcNow || _evidence.CapturedAtUtc > envelope.CreatedAt ||
                    _evidence.Observations is not { Count: > 0 and <= SuppliedEventDuplicateSnapshot.MaximumObservations })
                    throw new ArgumentException();
                snapshot = new(envelope.CorrelationId, envelope.CausationId!, _evidence.CapturedAtUtc, _evidence.Observations);
                if (snapshot.Observations.Any(observation => observation.TenantId != _evidence.TenantId ||
                    observation.SourceId != _evidence.SourceSystem)) throw new ArgumentException();
            }
            catch (ArgumentException)
            {
                return await RefuseAsync(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);
            }

            await EmitAsync(envelope, "started", "ASSESSING_SUPPLIED_EVENTS", ct);
            ct.ThrowIfCancellationRequested();
            var assessment = SuppliedEventDuplicateDetector.Detect(snapshot);
            var supported = assessment.ObservationCount > assessment.ScopedIdentityCount;
            var detail = JsonSerializer.Serialize(new
            {
                scope = "supplied-event-identity-duplicate-assertion", assertionSupported = supported,
                observationCount = assessment.ObservationCount, scopedIdentityCount = assessment.ScopedIdentityCount,
                repeatObservationCount = assessment.RepeatObservationCount,
                conflictingIdentityCount = assessment.ConflictingIdentityCount,
                additionalConflictingDigestCount = assessment.AdditionalConflictingDigestCount,
                sourceAuthenticityVerified = false, sourceCompletenessVerified = false,
                payloadDigestVerified = false, persistentReplayProtection = false, maliciousReplayVerified = false,
            });
            await EmitAsync(envelope, supported ? "failed" : "refused",
                supported ? "DUPLICATE_SUPPORTED" : "ASSERTION_NOT_SUPPORTED", ct);
            ct.ThrowIfCancellationRequested();
            return supported ? KrptDispatchResult.Ran(Id, envelope.CorrelationId) with { Detail = detail }
                : KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, "cancelled", "CANCELLED", timeout.Token);
            }
            catch (OperationCanceledException) when (timeout.IsCancellationRequested)
            {
                throw new OperationCanceledException("Duplicate-event cancellation audit timed out.", ct);
            }
            throw new OperationCanceledException(ct);
        }
    }

    private async Task<KrptDispatchResult> RefuseAsync(KrptEnvelope envelope, string status,
        KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "refused", status, ct);
        return KrptDispatchResult.Refuse(Id, Safe(envelope.CorrelationId), reason, status);
    }

    private async Task EmitAsync(KrptEnvelope envelope, string phase, string status, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var record = new KrptDuplicateEventAudit("krpt.security.duplicate-event." + phase,
            Safe(envelope.CorrelationId), Token(envelope.CausationId) ? envelope.CausationId : null,
            DateTimeOffset.UtcNow, Id, status);
        var loggingFailed = false;
        try { _logger.LogInformation("{KrptDuplicateEventAudit}", JsonSerializer.Serialize(record)); }
        catch (Exception)
        {
            loggingFailed = true;
            record = record with { EventType = "krpt.security.duplicate-event.failed", Status = "LOGGING_FAILED" };
        }
        try
        {
            await _audit.PublishAsync(record, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw new OperationCanceledException(ct); }
        catch (Exception) { throw new InvalidOperationException("Duplicate-event audit delivery failed."); }
        if (loggingFailed) throw new InvalidOperationException("Duplicate-event logging failed.");
    }

    private static string Safe(string? value) => Token(value) ? value! : "invalid";
    private static bool Token(string? value) => value is { Length: > 0 and <= 128 } &&
        char.IsAsciiLetterOrDigit(value[0]) &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':');
}