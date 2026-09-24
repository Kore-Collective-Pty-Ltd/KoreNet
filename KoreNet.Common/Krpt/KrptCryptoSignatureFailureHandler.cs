using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed class KrptCryptoSignatureFailureHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.CRYPTO.SIGNATURE_FAILURE";
    private readonly KrptEnvelope _producer;
    private readonly KrptCryptoVerifyAudit _result;
    private readonly IKrptCryptoVerifyAuditSink _auditSink;
    private readonly ILogger<KrptCryptoSignatureFailureHandler> _logger;

    public KrptCryptoSignatureFailureHandler(KrptEnvelope producer, KrptCryptoVerifyAudit result,
        IKrptCryptoVerifyAuditSink auditSink, ILogger<KrptCryptoSignatureFailureHandler> logger)
    {
        ArgumentNullException.ThrowIfNull(producer);
        ArgumentNullException.ThrowIfNull(result);
        ArgumentNullException.ThrowIfNull(auditSink);
        ArgumentNullException.ThrowIfNull(logger);
        _producer = producer with { EvidenceReferences = producer.EvidenceReferences?.ToArray() ?? [] };
        _result = result;
        _auditSink = auditSink;
        _logger = logger;
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (!ValidToken(envelope.CorrelationId) || !ValidToken(envelope.KrptId))
            throw new ArgumentException("Bounded correlation metadata is required.", nameof(envelope));
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
        {
            await EmitAsync(envelope, "refused", "UNSUPPORTED_MODE", ct);
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized,
                "Signature failure classification supports Validate mode only.");
        }
        if (!Matches(envelope))
        {
            await EmitAsync(envelope, "refused", "PRODUCER_EVIDENCE_MISMATCH", ct);
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "A bound INVALID_SIGNATURE result from the crypto verifier is required.");
        }
        await EmitAsync(envelope, "completed", "VERIFIER_SIGNATURE_FAILURE_RECORDED", ct);
        ct.ThrowIfCancellationRequested();
        return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                scope = "supplied-verifier-result-classification", signatureFailureObserved = true,
                sourceStatus = "INVALID_SIGNATURE", producerAuthenticated = false,
                keyTrusted = false, identityVerified = false, enforcementExecuted = false,
            }),
        };
    }

    private bool Matches(KrptEnvelope envelope) =>
        envelope.TriggerId == Id && envelope.Domain == "CRYPTO" && envelope.Kind == KrptKind.Alert &&
        envelope.Risk == KrptRisk.Critical && envelope.Authorization == KrptAuthorization.Service &&
        envelope.Boundary == KrptBoundary.InternalTruth && envelope.Version == "1.0.0" &&
        envelope.AuditClassification == "SECURITY" && envelope.DataClassification == "RESTRICTED" &&
        ValidToken(envelope.IdempotencyKey) && ValidToken(envelope.OrganizationId) && ValidToken(envelope.EntityId) &&
        envelope.OrganizationId == _producer.OrganizationId && envelope.EntityId == _producer.EntityId &&
        envelope.CorrelationId == _producer.CorrelationId && envelope.KrptId != _producer.KrptId &&
        envelope.CausationId == _producer.KrptId && envelope.SourceEventId == _producer.KrptId &&
        envelope.EvidenceReferences is { Count: 1 } && _producer.EvidenceReferences is { Count: 1 } &&
        ValidToken(envelope.EvidenceReferences[0]) && envelope.EvidenceReferences[0] == _producer.EvidenceReferences[0] &&
        _producer.TriggerId == KrptCryptoVerifyHandler.Id && _producer.Domain == "CRYPTO" &&
        _producer.Kind == KrptKind.Event && _producer.Risk == KrptRisk.Critical &&
        _producer.Authorization == KrptAuthorization.Service && _producer.Boundary == KrptBoundary.InternalTruth &&
        _producer.ExecutionMode == KrptExecutionMode.Validate && _producer.Version == "1.0.0" &&
        ValidToken(_producer.KrptId) && _result.KrptId == _producer.KrptId &&
        _result.TriggerId == KrptCryptoVerifyHandler.Id && _result.CorrelationId == _producer.CorrelationId &&
        _result.CausationId == _producer.CausationId && _result.EventType == "krpt.crypto.verify.failed" &&
        _result.Status == "INVALID_SIGNATURE" && _result.Severity == "High" &&
        _producer.CreatedAt != default && _producer.CreatedAt.Offset == TimeSpan.Zero &&
        _result.TimestampUtc.Offset == TimeSpan.Zero && envelope.CreatedAt.Offset == TimeSpan.Zero &&
        _result.TimestampUtc >= _producer.CreatedAt && envelope.CreatedAt >= _result.TimestampUtc;

    private static bool ValidToken(string? value) => !string.IsNullOrWhiteSpace(value) && value.Length <= 256;

    private async Task EmitAsync(KrptEnvelope envelope, string phase, string status, CancellationToken ct)
    {
        var audit = new KrptCryptoVerifyAudit($"krpt.crypto.signature_failure.{phase}",
            envelope.CorrelationId, envelope.CausationId, DateTimeOffset.UtcNow, Id, envelope.KrptId, status, "High");
        var loggingFailed = false;
        try
        {
            _logger.LogWarning("{KrptCryptoSignatureFailureAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
            audit = audit with { EventType = "krpt.crypto.signature_failure.failed", Status = "LOGGING_FAILED" };
        }
        await _auditSink.PublishAsync(audit, ct).WaitAsync(ct);
        ct.ThrowIfCancellationRequested();
        if (loggingFailed)
            throw new InvalidOperationException("Signature failure audit logging failed.");
    }
}