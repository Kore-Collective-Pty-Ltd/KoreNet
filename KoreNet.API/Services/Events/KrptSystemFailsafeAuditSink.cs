using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

public sealed class KrptSystemFailsafeAuditSink(IEventPublisher publisher) : IKrptSystemFailsafeAuditSink
{
    public async Task PublishAsync(KrptSystemFailsafeAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync("korenet-infrastructure-errors", new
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
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
