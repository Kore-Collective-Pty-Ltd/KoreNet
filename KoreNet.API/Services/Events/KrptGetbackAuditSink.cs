using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes GETBACK restitution observations to the bus. Refusals go to the compliance error topic:
/// the domain is auditClassification REGULATED over RESTRICTED data, so a recovery-case record
/// that cannot say which system produced it is a compliance signal, not a plumbing fault.
///
/// Refusals are CRITICAL rather than HIGH. Six of the eight triggers are themselves CRITICAL, and
/// an unattributable entry in a restitution case is the kind of gap someone would later try to
/// rely on. The payload restates fundsRecoveredByHandler=false so no consumer can read
/// krpt.getback.recover.completed as money having been returned.
/// </summary>
public sealed class KrptGetbackAuditSink(IEventPublisher publisher) : IKrptGetbackAuditSink
{
    public async Task PublishAsync(KrptGetbackAudit audit, CancellationToken ct)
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
                    source = "krpt-getback",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "CRITICAL" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    fundsRecoveredByHandler = false,
                    recoveryApprovedByHandler = false,
                    caseClosedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
