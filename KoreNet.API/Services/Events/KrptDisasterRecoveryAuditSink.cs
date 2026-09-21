using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes DR lifecycle observations to the bus. Refusals go to the infrastructure error topic
/// rather than settlement: a failed DR observation is an estate-availability signal, not a
/// financial one. The payload carries `recoveryPerformedByHandler = false` so a consumer cannot
/// read a recorded failover request as a failover that happened.
/// </summary>
public sealed class KrptDisasterRecoveryAuditSink(IEventPublisher publisher)
    : IKrptDisasterRecoveryAuditSink
{
    public async Task PublishAsync(KrptDisasterRecoveryAudit audit, CancellationToken ct)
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
                    source = "krpt-dr",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "OPERATIONAL",
                    recoveryPerformedByHandler = false,
                    estateAvailabilityVerified = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
