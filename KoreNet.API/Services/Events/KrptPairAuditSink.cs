using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes PAIR observations to the bus. Every trigger is auditClassification FINANCIAL, so refusals
/// go to the settlement error topic, matching the other FINANCIAL families (settlement, treasury,
/// ledger-merge) rather than the compliance topic used by the REGULATED ones.
///
/// ACTIVATE reports CRITICAL; the rest HIGH, following the catalog's own risk. The payload restates
/// pairActivatedByHandler=false and tradingPausedByHandler=false so no consumer can read
/// krpt.pair.activate.completed as a market having been opened, or krpt.pair.pause.completed as
/// trading having been halted.
/// </summary>
public sealed class KrptPairAuditSink(IEventPublisher publisher) : IKrptPairAuditSink
{
    public async Task PublishAsync(KrptPairAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var critical = audit.TriggerId == KrptPairActivateHandler.Id;
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused ? "korenet-settlement-errors" : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-pair",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? critical ? "CRITICAL" : "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "FINANCIAL",
                    pairActivatedByHandler = false,
                    tradingPausedByHandler = false,
                    pairDeprecatedByHandler = false,
                    humanApprovalVerified = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
