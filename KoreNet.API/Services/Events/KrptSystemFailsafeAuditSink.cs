using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

public sealed class KrptSystemFailsafeAuditSink(IEventPublisher publisher) : IKrptSystemFailsafeAuditSink
{
    public async Task PublishAsync(KrptSystemFailsafeAudit audit, CancellationToken ct)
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
            source = "krpt-system-failsafe",
            triggerId = audit.TriggerId,
            organizationId = audit.OrganizationId,
            failsafeReference = audit.FailsafeReference,
            severity = refused ? "HIGH" : "CRITICAL",
            status = audit.Status,
            failsafeEngagedByHandler = false,
        };
        try
        {
            // Sentinel sees refusals too: an unattributable failsafe claim is the anomaly it
            // exists to catch. A partial delivery throws, so the handler reports it unconfirmed.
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
