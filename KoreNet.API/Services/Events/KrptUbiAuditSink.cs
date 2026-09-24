using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes UBI observations to the bus. Every trigger is auditClassification REGULATED over PII, so
/// refusals go to the compliance topic without exception - an unattributable entry in a recipient's
/// payment history is a compliance signal, not a plumbing fault.
///
/// Severity tracks the catalog's own risk rather than being inflated: PAYMENT is CRITICAL, the rest
/// HIGH. SUSPEND is deliberately not promoted - the point about it needing only OPERATOR authority
/// is made where it belongs, in the handler's guard and tests, not by overstating a severity the
/// catalog sets at HIGH.
///
/// The payload restates paymentExecutedByHandler=false and paymentsSuspendedByHandler=false so no
/// consumer can read krpt.ubi.payment.completed as money having reached a recipient, or
/// krpt.ubi.suspend.completed as payments having been stopped.
/// </summary>
public sealed class KrptUbiAuditSink(IEventPublisher publisher) : IKrptUbiAuditSink
{
    public async Task PublishAsync(KrptUbiAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var critical = audit.TriggerId == KrptUbiPaymentHandler.Id;
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused ? "korenet-compliance-errors" : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-ubi",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? critical ? "CRITICAL" : "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    paymentExecutedByHandler = false,
                    paymentsSuspendedByHandler = false,
                    paymentsRestoredByHandler = false,
                    enrollmentApprovedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
