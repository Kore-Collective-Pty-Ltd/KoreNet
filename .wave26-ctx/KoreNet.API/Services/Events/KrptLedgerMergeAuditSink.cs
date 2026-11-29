using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `mergeReference` + `sourceSystem`, never a field named `merged` or
/// `balancesReconciled`, so a bus consumer cannot mistake a reported merge step for an applied
/// one. Refusals route to the settlement error topic: a merge step that cannot be attributed to
/// a tenant and a source is a ledger-integrity signal, not a quiet no-op.
/// </summary>
public sealed class KrptLedgerMergeAuditSink(IEventPublisher publisher) : IKrptLedgerMergeAuditSink
{
    public async Task PublishAsync(KrptLedgerMergeAudit audit, CancellationToken ct)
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
                source = "krpt-ledger-merge",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                mergeReference = audit.MergeReference,
                sourceSystem = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                ledgerMutatedByHandler = false,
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
