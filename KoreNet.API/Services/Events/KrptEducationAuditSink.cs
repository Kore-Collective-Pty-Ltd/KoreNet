using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes EDUCATION observations to the bus. Every trigger is auditClassification REGULATED over
/// PII, so refusals go to the compliance topic without exception - an unattributable entry in a
/// student's credential or grant history is a compliance signal, not a plumbing fault.
///
/// Severity follows the catalog's own risk: PAYMENT is CRITICAL, CREDENTIAL and GRANT are HIGH, the
/// rest MEDIUM. The payload restates credentialIssuedByHandler=false and paymentExecutedByHandler
/// =false so no consumer can read krpt.education.credential.completed as a qualification having
/// been conferred, or krpt.education.payment.completed as money having moved.
/// </summary>
public sealed class KrptEducationAuditSink(IEventPublisher publisher) : IKrptEducationAuditSink
{
    private static readonly HashSet<string> HighRiskTriggers = new(StringComparer.Ordinal)
    {
        KrptEducationCredentialHandler.Id,
        KrptEducationGrantHandler.Id,
    };

    public async Task PublishAsync(KrptEducationAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var severity =
            !refused ? "INFO"
            : audit.TriggerId == KrptEducationPaymentHandler.Id ? "CRITICAL"
            : HighRiskTriggers.Contains(audit.TriggerId) ? "HIGH"
            : "MEDIUM";
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused ? "korenet-compliance-errors" : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-education",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity,
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    credentialIssuedByHandler = false,
                    grantApprovedByHandler = false,
                    paymentExecutedByHandler = false,
                    academicContentRecordedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
