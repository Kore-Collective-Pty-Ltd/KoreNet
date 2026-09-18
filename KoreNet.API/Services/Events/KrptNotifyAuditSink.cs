using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes NOTIFY observations to the bus. The refusal topic is chosen per trigger rather than per
/// domain: six triggers are auditClassification OPERATIONAL, so an unattributable record is a
/// plumbing fault, but KRPT.NOTIFY.REGULATORY is REGULATED at CRITICAL and an unattributable
/// record there is a compliance signal.
///
/// The payload restates regulatorNotifiedByHandler=false and notificationSentByHandler=false.
/// Nothing in this path has a mail transport, an SMS gateway or outbound HTTP, and a consumer must
/// not read krpt.notify.regulatory.completed as the regulator having been told.
/// </summary>
public sealed class KrptNotifyAuditSink(IEventPublisher publisher) : IKrptNotifyAuditSink
{
    public async Task PublishAsync(KrptNotifyAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var regulated = audit.TriggerId == KrptNotifyRegulatoryHandler.Id;
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused
                    ? regulated ? "korenet-compliance-errors" : "korenet-infrastructure-errors"
                    : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-notify",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    recipientReference = audit.RecipientReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? (regulated ? "CRITICAL" : "HIGH") : "INFO",
                    status = audit.Status,
                    auditClassification = regulated ? "REGULATED" : "OPERATIONAL",
                    notificationSentByHandler = false,
                    deliveryConfirmedByHandler = false,
                    regulatorNotifiedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
