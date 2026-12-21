using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes the observational RECON lifecycle events to the bus. Every trigger is
/// auditClassification FINANCIAL, so refusals go to the settlement error topic, matching the other
/// FINANCIAL families.
///
/// EXCEPTION and APPROVE are CRITICAL; the rest HIGH, following the catalog's own risk. The payload
/// restates reconciliationCompletedByHandler=false and approvalGrantedByHandler=false so no
/// consumer can read krpt.recon.complete.completed as two ledgers having been agreed, or
/// krpt.recon.approve.completed as a break having been signed off.
/// </summary>
public sealed class KrptReconLifecycleAuditSink(IEventPublisher publisher)
    : IKrptReconLifecycleAuditSink
{
    private static readonly HashSet<string> CriticalTriggers = new(StringComparer.Ordinal)
    {
        KrptReconExceptionHandler.Id,
        KrptReconApproveHandler.Id,
    };

    public async Task PublishAsync(KrptReconLifecycleAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var critical = CriticalTriggers.Contains(audit.TriggerId);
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
                    source = "krpt-recon",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? critical ? "CRITICAL" : "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "FINANCIAL",
                    reconciliationCompletedByHandler = false,
                    approvalGrantedByHandler = false,
                    resolutionProposedByHandler = false,
                    exceptionRaisedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
