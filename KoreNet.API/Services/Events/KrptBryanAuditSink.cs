using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes BRYAN advisory observations to the bus.
///
/// The domain is auditClassification OPERATIONAL over INTERNAL data, so refusals would ordinarily
/// be an infrastructure signal - and for the five advisory triggers that is what they are. The
/// three CRITICAL ones are different: EXECUTION_PROPOSAL, EXECUTION_BLOCKED and
/// HUMAN_APPROVAL_REQUIRED are the points where the advisory layer touches a policy control, so an
/// entry there that cannot say which analyser produced it is a hole in that control's audit trail
/// rather than a plumbing fault. Those go to the compliance topic.
///
/// The payload restates executionProposedByHandler=false and approvalGrantedByHandler=false so no
/// consumer can read krpt.bryan.execution_proposal.completed as an execution, or
/// krpt.bryan.human_approval_required.completed as an approval having been given.
/// </summary>
public sealed class KrptBryanAuditSink(IEventPublisher publisher) : IKrptBryanAuditSink
{
    private static readonly HashSet<string> PolicyControlTriggers = new(StringComparer.Ordinal)
    {
        KrptBryanExecutionProposalHandler.Id,
        KrptBryanExecutionBlockedHandler.Id,
        KrptBryanHumanApprovalRequiredHandler.Id,
    };

    public async Task PublishAsync(KrptBryanAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var policyControl = PolicyControlTriggers.Contains(audit.TriggerId);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused
                    ? policyControl ? "korenet-compliance-errors" : "korenet-infrastructure-errors"
                    : "sentinel-events",
                new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-bryan",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? policyControl ? "CRITICAL" : "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "OPERATIONAL",
                    executionProposedByHandler = false,
                    executionBlockedByHandler = false,
                    approvalGrantedByHandler = false,
                    policyControlEvaluatedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
