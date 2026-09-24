using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Every EMERGENCY event is reported at CRITICAL, refusals included: a refused pause observation
/// means a circuit breaker was reported and the record could not be taken, which is not routine.
/// The payload names `pauseReference`, never `pauseApplied`, so a bus consumer cannot mistake an
/// observation for an actuation.
/// </summary>
public sealed class KrptEmergencyAuditSink(IEventPublisher publisher) : IKrptEmergencyAuditSink
{
    public async Task PublishAsync(KrptEmergencyAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var payload = new
        {
            eventType = audit.EventType,
            correlationId = audit.CorrelationId,
            causationId = audit.CausationId,
            timestampUtc = audit.TimestampUtc,
            source = "krpt-emergency",
            triggerId = audit.TriggerId,
            organizationId = audit.OrganizationId,
            actorId = audit.ActorId,
            pauseReference = audit.PauseReference,
            severity = "CRITICAL",
            status = audit.Status,
            refused,
            auditClassification = "IMMUTABLE_EVIDENCE",
            pauseAppliedByHandler = false,
            killSwitchArmedByHandler = false,
            financialStateChanged = false,
        };
        try
        {
            // Sentinel sees refusals too: an unattributable pause claim is the anomaly it exists
            // to catch. A partial delivery throws, so the handler reports it as unconfirmed.
            foreach (var topic in new[] { "sentinel-events", "korenet-infrastructure-errors" })
            {
                // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
                await publisher.PublishAsync(topic, payload, ct).WaitAsync(ct);
            }
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
