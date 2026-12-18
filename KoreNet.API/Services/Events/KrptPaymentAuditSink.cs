using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `paymentReference` + `referenceShape` and no figure, and states on every
/// message that this handler executed nothing and confirmed nothing. A bus consumer must not be
/// able to read a reported payment event as a bank confirmation or a settled payment - fabricated
/// confirmations are the failure this domain exists to prevent.
/// </summary>
public sealed class KrptPaymentAuditSink(IEventPublisher publisher) : IKrptPaymentAuditSink
{
    public async Task PublishAsync(KrptPaymentAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-payment-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-payment",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                paymentReference = audit.PaymentReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                paymentExecutedByHandler = false,
                fundsMovedByHandler = false,
                bankConfirmationVerified = false,
                settlementVerified = false,
                financialStateChanged = false,
                externalAuthorityVerified = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
