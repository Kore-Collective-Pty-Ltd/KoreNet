using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes OBSERVABILITY telemetry observations to the bus. Refusals go to the infrastructure
/// error topic - an unattributable log line or alert is an operational signal, not a financial
/// one. The payload carries `measurementTakenByHandler = false` so a consumer cannot read a
/// recorded alert as a measurement KoreNet performed.
/// </summary>
public sealed class KrptTelemetryAuditSink(IEventPublisher publisher) : IKrptTelemetryAuditSink
{
    public async Task PublishAsync(KrptTelemetryAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused ? "korenet-infrastructure-errors" : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-observability",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "OPERATIONAL",
                    measurementTakenByHandler = false,
                    serviceHealthVerified = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
