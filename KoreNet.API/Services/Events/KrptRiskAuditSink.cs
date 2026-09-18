using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes RISK classification observations to the bus. Refusals go to the compliance error topic:
/// the domain is auditClassification REGULATED, and a classification record that cannot say which
/// engine produced it is a compliance signal rather than a plumbing fault.
///
/// The payload restates riskAssessedByHandler=false and classificationReliedUpon=false. This
/// matters more here than in most domains because the triggers are named after severities - a
/// consumer seeing krpt.risk.low.completed must not read it as a decision that the subject is low
/// risk, which is the classification that lets a payment through.
/// </summary>
public sealed class KrptRiskAuditSink(IEventPublisher publisher) : IKrptRiskAuditSink
{
    public async Task PublishAsync(KrptRiskAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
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
                    source = "krpt-risk",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    riskAssessedByHandler = false,
                    sanctionsCheckedByHandler = false,
                    classificationReliedUpon = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
