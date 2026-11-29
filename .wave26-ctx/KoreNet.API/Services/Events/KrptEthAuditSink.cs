using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries the chain reference verbatim - the data is PUBLIC and the hash is the
/// evidence - always alongside `onChainVerified: false` and its shape, so a reference that merely
/// looks like a transaction hash can never be mistaken for a verified anchor. No confirmation
/// count, block number or finality claim is published: the catalog scopes this domain to a
/// verification adapter, and an explorer is evidence, never settlement authority.
/// </summary>
public sealed class KrptEthAuditSink(IEventPublisher publisher) : IKrptEthAuditSink
{
    public async Task PublishAsync(KrptEthAudit audit, CancellationToken ct)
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
                source = "krpt-eth",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                chainReference = audit.ChainReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "PUBLIC",
                onChainVerified = false,
                chainQueriedByHandler = false,
                contractVerifiedByHandler = false,
                settlementAuthorityClaimed = false,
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
