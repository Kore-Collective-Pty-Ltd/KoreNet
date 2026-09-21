using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

public sealed class KrptSystemEmergencyStopAuditSink(IEventPublisher publisher)
    : IKrptSystemEmergencyStopAuditSink
{
    public async Task PublishAsync(KrptSystemEmergencyStopAudit audit, CancellationToken ct)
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
            source = "krpt-system-emergency-stop",
            triggerId = audit.TriggerId,
            organizationId = audit.OrganizationId,
            stopReference = audit.StopReference,
            // A CRITICAL trigger is never routine, so even a refusal is reported at CRITICAL.
            severity = "CRITICAL",
            status = audit.Status,
            refused,
            killSwitchArmedByHandler = false,
            financialStateChanged = false,
        };
        try
        {
            // Sentinel sees refusals too: an unattributable stop claim is the anomaly it exists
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
