using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes IFICH rule-evaluation observations to the bus. Refusals go to the compliance error
/// topic: the domain is auditClassification REGULATED throughout, and a gate record that cannot
/// say which engine produced it is a compliance signal rather than a plumbing fault.
///
/// The payload restates itemBlockedByHandler=false and itemReleasedByHandler=false. BLOCK is an
/// EMERGENCY_STOP command and RELEASE runs under HUMAN_APPROVAL, so a consumer must not read
/// krpt.ifich.release.completed as an item having been released.
/// </summary>
public sealed class KrptIfichAuditSink(IEventPublisher publisher) : IKrptIfichAuditSink
{
    public async Task PublishAsync(KrptIfichAudit audit, CancellationToken ct)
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
                    source = "krpt-ifich",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    ruleEvaluatedByHandler = false,
                    itemBlockedByHandler = false,
                    itemReleasedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
