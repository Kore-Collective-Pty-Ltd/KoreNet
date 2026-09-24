using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `genesisReference` + `referenceShape`, never a field named `genesisHash` or
/// `txHash`, so a bus consumer cannot read an unverified reference as a committed genesis. The
/// catalog classifies this domain IMMUTABLE_EVIDENCE; a refusal is published at CRITICAL because
/// the domain's declared risk is CRITICAL and a broken genesis lifecycle is not recoverable by
/// retry.
/// </summary>
public sealed class KrptGenesisAuditSink(IEventPublisher publisher) : IKrptGenesisAuditSink
{
    public async Task PublishAsync(KrptGenesisAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-infrastructure-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-genesis",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                genesisReference = audit.GenesisReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "CRITICAL" : "INFO",
                status = audit.Status,
                auditClassification = "IMMUTABLE_EVIDENCE",
                dataClassification = "RESTRICTED",
                genesisCommittedByHandler = false,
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
