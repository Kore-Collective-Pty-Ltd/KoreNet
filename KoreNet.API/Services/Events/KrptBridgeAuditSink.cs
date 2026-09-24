using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `bridgeReference` + `referenceShape`, never a field named `txHash`, so a bus
/// consumer cannot mistake a reported bridge event for a confirmed cross-chain settlement. Both
/// chain-verified flags are emitted false because nothing in this path read either chain, and no
/// transfer amount is emitted at all - a number here would read as a settled quantity.
/// </summary>
public sealed class KrptBridgeAuditSink(IEventPublisher publisher) : IKrptBridgeAuditSink
{
    public async Task PublishAsync(KrptBridgeAudit audit, CancellationToken ct)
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
                source = "krpt-bridge",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                bridgeReference = audit.BridgeReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                valueMovedByHandler = false,
                sourceChainVerified = false,
                destinationChainVerified = false,
                custodyChangedByHandler = false,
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
