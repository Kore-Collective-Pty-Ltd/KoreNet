using Common.Fabric.Messaging;
using ControlPlaneEvents.Models;
using Microsoft.Extensions.Logging;

namespace ControlPlaneEvents.Publisher;

/// <summary>
/// Default implementation that routes via the <see cref="IMessageBus"/> which is already
/// wired with the <c>EventHubMirroringMessageBus</c> decorator in AddCommonFabric —
/// so a single <c>PublishAsync</c> reaches both Service Bus and Event Hub.
/// </summary>
public sealed class ControlPlaneEventPublisher : IControlPlaneEventPublisher
{
    private readonly IMessageBus _bus;
    private readonly ILogger<ControlPlaneEventPublisher> _logger;

    public ControlPlaneEventPublisher(IMessageBus bus, ILogger<ControlPlaneEventPublisher> logger)
    {
        _bus = bus;
        _logger = logger;
    }

    public async Task PublishAsync(ControlPlaneEvent evt, CancellationToken ct = default)
    {
        var topic = string.IsNullOrWhiteSpace(evt.Topic)
            ? ControlPlaneTopics.ForEventType(evt.EventType)
            : evt.Topic;

        _logger.LogInformation(
            "ControlPlaneEvent: {EventType} severity={Severity} correlationId={CorrelationId} source={Source} topic={Topic}",
            evt.EventType, evt.Severity, evt.CorrelationId, evt.Source, topic);

        try
        {
            await _bus.PublishAsync(topic, evt).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            // Control-plane event publish failure is critical — log as error but do not
            // swallow: callers must surface this so Sentinel / Praetor can escalate.
            _logger.LogError(ex,
                "CRITICAL: Failed to publish ControlPlaneEvent {EventType} (correlationId={CorrelationId}) to topic '{Topic}'.",
                evt.EventType, evt.CorrelationId, topic);
            throw;
        }
    }

    public Task PublishAsync(
        string eventType,
        string correlationId,
        string source,
        string severity,
        object? payload = null,
        IEnumerable<string>? evidenceRefs = null,
        CancellationToken ct = default)
    {
        var evt = new ControlPlaneEvent
        {
            EventType = eventType,
            CorrelationId = correlationId,
            Source = source,
            Severity = severity,
            Payload = payload,
            EvidenceRefs = evidenceRefs?.ToList() ?? [],
            Topic = ControlPlaneTopics.ForEventType(eventType)
        };
        return PublishAsync(evt, ct);
    }
}
