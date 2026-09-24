using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `poolReference` (a pseudonym) + `referenceShape` and never a balance,
/// buffer level, coverage ratio or shortfall, so a bus consumer cannot mistake a reported pool
/// event for a measured position. KoreNet has previously displayed seeded nostro balances as
/// real holdings; publishing a figure here would recreate that failure on the bus, where it
/// would be indistinguishable from a measured one.
/// </summary>
public sealed class KrptLiquidityAuditSink(IEventPublisher publisher) : IKrptLiquidityAuditSink
{
    public async Task PublishAsync(KrptLiquidityAudit audit, CancellationToken ct)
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
                source = "krpt-liquidity",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                poolReference = audit.PoolReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                rebalancedByHandler = false,
                balanceVerifiedByHandler = false,
                financialStateChanged = false,
                externalAuthorityVerified = false,
                fundsMovedByHandler = false,
                fundsReservedByHandler = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
