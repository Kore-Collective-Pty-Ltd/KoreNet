using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `tokenReference` + `referenceShape` and never an amount, a supply figure, a
/// backing figure or a field named `txHash`, so a bus consumer cannot mistake a reported token
/// lifecycle event for a verified change in supply.
/// </summary>
public sealed class KrptTokenAuditSink(IEventPublisher publisher) : IKrptTokenAuditSink
{
    public async Task PublishAsync(KrptTokenAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-compliance-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-token",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                tokenReference = audit.TokenReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                tokenSupplyChangedByHandler = false,
                mintedByHandler = false,
                burnedByHandler = false,
                supplyVerifiedByHandler = false,
                backingVerifiedByHandler = false,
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
