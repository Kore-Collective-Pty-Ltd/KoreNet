using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `treasuryReference` + `referenceShape` and never a balance, reserve or
/// allocation figure, so a bus consumer cannot mistake a reported treasury event for a verified
/// holding. KoreNet has previously displayed seeded nostro balances as real; publishing the
/// number here would recreate that failure on the bus.
/// </summary>
public sealed class KrptTreasuryAuditSink(IEventPublisher publisher) : IKrptTreasuryAuditSink
{
    public async Task PublishAsync(KrptTreasuryAudit audit, CancellationToken ct)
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
                source = "krpt-treasury",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                treasuryReference = audit.TreasuryReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                mintedByHandler = false,
                allocatedByHandler = false,
                reserveVerifiedByHandler = false,
                balanceVerifiedByHandler = false,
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
