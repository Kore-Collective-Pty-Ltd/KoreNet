using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed class KrptConfigInvalidHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.CONFIG.INVALID";
    private readonly KrptEnvelope _producer;
    private readonly KrptSchemaValidationAudit _result;
    private readonly IKrptSchemaValidationAuditSink _audit;
    private readonly ILogger<KrptConfigInvalidHandler> _logger;

    internal KrptConfigInvalidHandler(KrptEnvelope producer, KrptSchemaValidationAudit result,
        IKrptSchemaValidationAuditSink audit, ILogger<KrptConfigInvalidHandler> logger)
    {
        _producer = producer;
        _result = result;
        _audit = audit;
        _logger = logger;
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (!Matches(envelope))
        {
            await EmitAsync(envelope, "refused", "PRODUCER_EVIDENCE_MISMATCH", ct);
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, "A bound in-process catalog parser rejection is required.");
        }
        await EmitAsync(envelope, "observed", "CATALOG_PARSER_REJECTION_RECORDED", ct);
        return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                scope = "supplied-canonical-krpt-catalog", sourceStatus = _result.Status,
                malformedConfigurationObserved = true, authenticityVerified = false,
                deployedConfigurationVerified = false, externalConnectivityEvaluated = false,
                configurationChanged = false, durableAcceptance = false,
            }),
        };
    }

    private bool Matches(KrptEnvelope target) =>
        target.TriggerId == Id && target.Domain == "SYSTEM" && target.Kind == KrptKind.Alert &&
        target.Risk == KrptRisk.High && target.Authorization == KrptAuthorization.Service &&
        target.Boundary == KrptBoundary.InternalTruth && target.Version == "1.0.0" &&
        target.ExecutionMode == KrptExecutionMode.Validate &&
        target.AuditClassification == "OPERATIONAL" && target.DataClassification == "INTERNAL" &&
        target.OrganizationId == _producer.OrganizationId && target.EntityId == _producer.EntityId &&
        target.SourceSystem == _producer.SourceSystem && target.CorrelationId == _producer.CorrelationId &&
        target.KrptId == KrptConfigInvalidAdapter.DerivedIdentity(_producer) &&
        target.IdempotencyKey == target.KrptId && target.CausationId == _producer.KrptId &&
        target.SourceEventId == _producer.KrptId && target.Severity == KrptSeverity.High &&
        target.EvidenceReferences is not null && target.EvidenceReferences.SequenceEqual(new[] { _producer.KrptId }) &&
        _result.TriggerId == KrptSchemaValidationHandler.Id &&
        _result.EventType == "krpt.schema.validation.failed" && _result.Status == "PARSER_REJECTED" &&
        _result.Severity == KrptSeverity.High && _result.CorrelationId == _producer.CorrelationId &&
        _result.CausationId == _producer.CausationId &&
        _result.TimestampUtc.Offset == TimeSpan.Zero && _result.TimestampUtc >= _producer.CreatedAt &&
        target.CreatedAt == _result.TimestampUtc;

    private async Task EmitAsync(KrptEnvelope envelope, string phase, string status, CancellationToken ct)
    {
        var record = new KrptSchemaValidationAudit($"krpt.config.invalid.{phase}",
            envelope.CorrelationId, envelope.CausationId, DateTimeOffset.UtcNow, Id, status, KrptSeverity.High);
        var loggingFailed = false;
        try
        {
            _logger.LogWarning("{KrptConfigInvalidAudit}", JsonSerializer.Serialize(record));
        }
        catch (Exception)
        {
            loggingFailed = true;
            record = record with { EventType = "krpt.config.invalid.failed", Status = "LOGGING_FAILED" };
        }
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await _audit.PublishAsync(record, deadline.Token).WaitAsync(deadline.Token);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Configuration invalid audit cancelled; delivery may be ambiguous.", ct);
        }
        // The bound expiring is not the sink failing; without this it is reported as a delivery
        // failure because the caller's token is not cancelled. A cancellation carrying a foreign
        // token is still a delivery failure, so the local deadline must have fired.
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Configuration invalid audit delivery");
        }
        catch (Exception)
        {
            try
            {
                _logger.LogError("{KrptConfigInvalidAudit}", JsonSerializer.Serialize(record with
                {
                    EventType = "krpt.config.invalid.delivery.failed", Status = "AUDIT_DELIVERY_UNCONFIRMED",
                }));
            }
            catch (Exception)
            {
                throw new InvalidOperationException("Configuration invalid audit delivery and logging failed.");
            }
            throw new InvalidOperationException("Configuration invalid audit delivery is unconfirmed; no automatic retry.");
        }
        ct.ThrowIfCancellationRequested();
        if (loggingFailed)
            throw new InvalidOperationException("Configuration invalid audit logging failed.");
    }
}