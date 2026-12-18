using KoreNet.Posting.Events;

namespace KoreNet.Posting.Services;

/// <summary>
/// Event publisher interface for posting events.
/// PRODUCTION ENFORCEMENT: Azure Service Bus is the sole event transport on KoreNet.
/// </summary>
public interface IPostingEventPublisher
{
    Task<EventPublishResult> PublishAsync<T>(T eventData, CancellationToken ct = default) where T : PostingEventBase;
    Task<EventPublishResult> PublishPostingAppliedAsync(PostingAppliedEvent eventData, CancellationToken ct = default);
    Task<EventPublishResult> PublishPostingRejectedAsync(PostingRejectedEvent eventData, CancellationToken ct = default);
    Task<EventPublishResult> PublishReconciliationCompletedAsync(ReconciliationCompletedEvent eventData, CancellationToken ct = default);
    Task<EventPublishResult> PublishReconciliationFailedAsync(ReconciliationFailedEvent eventData, CancellationToken ct = default);
    Task<EventPublishResult> PublishAdmissibilityCheckedAsync(AdmissibilityCheckedEvent eventData, CancellationToken ct = default);
    Task<EventPublishResult> PublishBalanceSnapshotAsync(BalanceSnapshotEvent eventData, CancellationToken ct = default);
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
