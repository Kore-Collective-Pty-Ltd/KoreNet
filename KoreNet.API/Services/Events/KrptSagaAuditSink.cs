using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

public sealed class KrptSagaAuditSink(IEventPublisher publisher) : IKrptSagaAuditSink
{
    public async Task PublishAsync(KrptSagaAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            await publisher.PublishAsync(
                refused ? "korenet-compliance-errors" : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-saga",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "CRITICAL" : "INFO",
                    status = audit.Status,
                    auditClassification = "FINANCIAL",
                    compensationExecutedByHandler = false,
                    financialEffectReversedByHandler = false,
                    sagaPausedByHandler = false,
                    sagaResumedByHandler = false,
                    reconciliationPerformedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}