using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `subjectReference` plus its shape, never the raw counterparty
/// or approver identifier, and neither a swap figure nor a compliance verdict - publishing either
/// would put a rate KoreNet did not compute, or a screening result it did not reach, onto the bus.
/// The execution flags are emitted false because nothing in this path quoted, authorized, executed,
/// settled or reversed a swap.
/// </summary>
public sealed class KrptSwapAuditSink(IEventPublisher publisher) : IKrptSwapAuditSink
{
    public async Task PublishAsync(KrptSwapAudit audit, CancellationToken ct)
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
                source = "krpt-swap",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                quoteProducedByHandler = false,
                approvalGrantedByHandler = false,
                swapExecutedByHandler = false,
                settlementPerformedByHandler = false,
                reversalPerformedByHandler = false,
                sanctionsScreenedByHandler = false,
                jurisdictionVerifiedByHandler = false,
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
