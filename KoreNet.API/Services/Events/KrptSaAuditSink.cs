using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a <c>subjectReference</c> pseudonym plus the REQUESTED <c>runbookId</c>, and
/// never an execution result, an approval decision, an RBAC determination, a bank response or an
/// amount, so a bus consumer cannot mistake a requested remediation for a performed one.
///
/// That distinction carries the domain's weight. RB-SA-004 escalates a posting delay to a bank and
/// is declared <c>EXTERNAL_VERIFIED_FACT</c>; RB-SA-005 classifies a compliance hold. A
/// status-shaped payload published here would restate either as KoreNet's own finding, which is
/// exactly how an unactioned escalation comes to look actioned and an unreviewed hold comes to look
/// determined.
///
/// Refusals route to korenet-compliance-errors rather than a settlement topic: an SA request that
/// cannot be attributed to a source system is a governance failure about who is asking for
/// remediation, not a settlement fault.
/// </summary>
public sealed class KrptSaAuditSink(IEventPublisher publisher) : IKrptSaAuditSink
{
    public async Task PublishAsync(KrptSaAudit audit, CancellationToken ct)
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
                source = "krpt-sa",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                requestedRunbookId = audit.RunbookId,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "REGULATED",
                dataClassification = "RESTRICTED",
                runbookExecutedByHandler = false,
                remediatedByHandler = false,
                sweepPerformedByHandler = false,
                caseOpenedByHandler = false,
                approvalGrantedByHandler = false,
                approvalPolicyEvaluatedByHandler = false,
                rbacVerifiedByHandler = false,
                bankNotifiedByHandler = false,
                bankResponseObservedByHandler = false,
                complianceHoldClassifiedByHandler = false,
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
