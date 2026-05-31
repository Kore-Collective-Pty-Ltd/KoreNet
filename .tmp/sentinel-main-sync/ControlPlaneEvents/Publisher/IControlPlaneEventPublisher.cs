using ControlPlaneEvents.Models;

namespace ControlPlaneEvents.Publisher;

/// <summary>
/// Publishes <see cref="ControlPlaneEvent"/> to both the authoritative Service Bus topic
/// and the Event Hub control-plane stream via the <see cref="Common.Fabric.Messaging.IMessageBus"/>
/// decorator chain.
/// </summary>
public interface IControlPlaneEventPublisher
{
    /// <summary>
    /// Publish a control-plane event. Topic routing is resolved automatically
    /// from the event type unless overridden in <paramref name="evt"/>.
    /// MUST be called before returning from any Sentinel trigger or module state change.
    /// </summary>
    Task PublishAsync(ControlPlaneEvent evt, CancellationToken ct = default);

    /// <summary>
    /// Convenience overload — builds and publishes an event in one call.
    /// </summary>
    Task PublishAsync(
        string eventType,
        string correlationId,
        string source,
        string severity,
        object? payload = null,
        IEnumerable<string>? evidenceRefs = null,
        CancellationToken ct = default);
}
