using KoreNet.Activation.Events;

namespace KoreNet.Activation.Services;

/// <summary>
/// Event publisher interface for activation events.
/// PRODUCTION ENFORCEMENT: Azure Service Bus is the sole event transport on KoreNet.
/// </summary>
public interface IActivationEventPublisher
{
    Task<EventPublishResult> PublishAsync<T>(T eventData, CancellationToken ct = default) where T : ActivationEventBase;
    Task<EventPublishResult> PublishActivationStartedAsync(ActivationStartedEvent eventData, CancellationToken ct = default);
    Task<EventPublishResult> PublishActivationCompletedAsync(ActivationCompletedEvent eventData, CancellationToken ct = default);
    Task<EventPublishResult> PublishActivationStateChangedAsync(ActivationStateChangedEvent eventData, CancellationToken ct = default);
    Task<EventPublishResult> PublishActivationFailedAsync(ActivationFailedEvent eventData, CancellationToken ct = default);
}

/// <summary>
/// Result of event publishing operation
/// </summary>
public class EventPublishResult
{
    public bool Success { get; set; }
    public string EventId { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public string? ErrorMessage { get; set; }
    public DateTime PublishedAtUtc { get; set; } = DateTime.UtcNow;
    public List<string> FailedChannels { get; set; } = new();
    public string SuccessfulChannel { get; set; } = string.Empty;
}
