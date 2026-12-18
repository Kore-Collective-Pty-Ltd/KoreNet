using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `settlementReference` + `referenceShape` and never an amount, a
/// confirmation reference or a field named `txHash`, so a bus consumer cannot mistake a
/// reported transition for settled value. A local HMAC digest was once published in this
/// repository as `tx_hash`; publishing the same shape here would recreate that failure on the
/// bus, where downstream systems would treat it as an anchor nobody ever verified.
/// </summary>
public sealed class KrptSettlementAuditSink(IEventPublisher publisher) : IKrptSettlementAuditSink
{
    public async Task PublishAsync(KrptSettlementAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-settlement-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-settlement",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                settlementReference = audit.SettlementReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "IMMUTABLE_EVIDENCE",
                dataClassification = "RESTRICTED",
                settledByHandler = false,
                finalityVerifiedByHandler = false,
                onChainVerified = false,
                bankConfirmationVerified = false,
                reconciledByHandler = false,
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
