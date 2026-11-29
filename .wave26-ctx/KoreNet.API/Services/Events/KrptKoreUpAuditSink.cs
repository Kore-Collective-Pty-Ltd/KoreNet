using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `accountReference` plus its shape, never the raw wallet-holder
/// identifier, and no figure at all - a number here would read as a consumer's balance or payout
/// amount that KoreNet had read. The execution flags are emitted false because nothing in this path
/// paid, refunded, suspended or restored anything.
/// </summary>
public sealed class KrptKoreUpAuditSink(IEventPublisher publisher) : IKrptKoreUpAuditSink
{
    public async Task PublishAsync(KrptKoreUpAudit audit, CancellationToken ct)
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
                source = "krpt-koreup",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                accountReference = audit.AccountReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                balanceUpdatedByHandler = false,
                balanceVerified = false,
                paymentExecutedByHandler = false,
                payoutExecutedByHandler = false,
                refundIssuedByHandler = false,
                accountSuspendedByHandler = false,
                accountRestoredByHandler = false,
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
