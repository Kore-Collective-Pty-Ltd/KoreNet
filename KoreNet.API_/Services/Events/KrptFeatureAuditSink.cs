using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

public sealed class KrptFeatureAuditSink(IEventPublisher publisher) : IKrptFeatureAuditSink
{
    public async Task PublishAsync(KrptFeatureAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-infrastructure-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-feature-flag",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                featureKey = audit.FeatureKey,
                severity = refused ? "MEDIUM" : "INFO",
                status = audit.Status,
                flagMutatedByHandler = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
