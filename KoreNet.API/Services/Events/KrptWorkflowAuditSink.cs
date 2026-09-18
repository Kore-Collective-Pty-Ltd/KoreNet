using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes LAURA workflow observations to the bus. Refusals go to the infrastructure error topic -
/// an unattributable workflow or notification record is an operational signal, not a financial
/// one. The payload carries `approvalGrantedByHandler = false` so a consumer cannot read a
/// recorded WORKFLOW_APPROVAL observation as an approval that was given.
/// </summary>
public sealed class KrptWorkflowAuditSink(IEventPublisher publisher) : IKrptWorkflowAuditSink
{
    public async Task PublishAsync(KrptWorkflowAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused ? "korenet-infrastructure-errors" : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-laura",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "OPERATIONAL",
                    approvalGrantedByHandler = false,
                    workflowAdvancedByHandler = false,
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
