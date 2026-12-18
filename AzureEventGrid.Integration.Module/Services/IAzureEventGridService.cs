using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace AzureEventGrid.Integration.Module.Services;

public interface IAzureEventGridService
{
    Task<EventPublishResult> PublishEventAsync(EventGridEvent eventData);
    Task<EventPublishResult> PublishBatchAsync(IEnumerable<EventGridEvent> events);
    Task<EventSubscription> CreateSubscriptionAsync(SubscriptionRequest request);
    Task<EventSubscription> GetSubscriptionAsync(string subscriptionId);
    Task<IEnumerable<EventSubscription>> ListSubscriptionsAsync(string topicName);
    Task<bool> DeleteSubscriptionAsync(string subscriptionId);
    Task<EventGridTopicInfo> CreateTopicAsync(TopicRequest request);
    Task<EventGridTopicInfo> GetTopicAsync(string topicName);
    Task<IEnumerable<EventGridTopicInfo>> ListTopicsAsync();
    Task<bool> DeleteTopicAsync(string topicName);
    Task<EventDeliveryStatus> GetDeliveryStatusAsync(string eventId);
    Task<IEnumerable<DeadLetterEvent>> GetDeadLetterEventsAsync(string subscriptionId);
    Task<bool> ReplayDeadLetterEventAsync(string eventId);
    Task<EventGridHealth> GetHealthAsync();
}

public record EventGridEvent(
    string Id,
    string EventType,
    string Subject,
    object Data,
    DateTime EventTime,
    string DataVersion,
    string Topic);

public record EventPublishResult(
    bool Success,
    string EventId,
    string Message,
    DateTime PublishedAt);

public record SubscriptionRequest(
    string Name,
    string TopicName,
    string EndpointUrl,
    string EndpointType,
    IEnumerable<string> IncludedEventTypes,
    Dictionary<string, string> Filters);

public record EventSubscription(
    string Id,
    string Name,
    string TopicName,
    string EndpointUrl,
    string EndpointType,
    IEnumerable<string> IncludedEventTypes,
    string ProvisioningState,
    DateTime CreatedAt);

public record TopicRequest(
    string Name,
    string Location,
    Dictionary<string, string> Tags);

public record EventGridTopicInfo(
    string Id,
    string Name,
    string Endpoint,
    string Location,
    string ProvisioningState,
    DateTime CreatedAt);

public record EventDeliveryStatus(
    string EventId,
    string Status,
    int DeliveryAttempts,
    DateTime? LastDeliveryAttempt,
    string LastDeliveryError);

public record DeadLetterEvent(
    string EventId,
    string EventType,
    string Subject,
    object Data,
    string DeadLetterReason,
    DateTime DeadLetteredAt);

public record EventGridHealth(
    bool IsHealthy,
    int ActiveTopics,
    int ActiveSubscriptions,
    long EventsPublishedToday,
    long EventsDeliveredToday,
    long DeadLetterCount);
