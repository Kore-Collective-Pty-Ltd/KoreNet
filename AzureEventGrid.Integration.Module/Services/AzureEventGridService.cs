using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace AzureEventGrid.Integration.Module.Services;

public class AzureEventGridService : IAzureEventGridService
{
    private readonly ILogger<AzureEventGridService> _logger;
    private readonly ConcurrentDictionary<string, TopicInfo> _topics = new();
    private readonly ConcurrentDictionary<string, EventSubscription> _subscriptions = new();
    private readonly ConcurrentDictionary<string, EventDeliveryStatus> _deliveryStatus = new();
    private readonly ConcurrentDictionary<string, DeadLetterEvent> _deadLetterEvents = new();
    private long _eventsPublishedToday;
    private long _eventsDeliveredToday;

    public AzureEventGridService(ILogger<AzureEventGridService> logger)
    {
        _logger = logger;
    }

    public async Task<EventPublishResult> PublishEventAsync(EventGridEvent eventData)
    {
        _logger.LogInformation("Publishing event {EventId} of type {EventType} to topic {Topic}",
            eventData.Id, eventData.EventType, eventData.Topic);

        var eventId = eventData.Id ?? Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _eventsPublishedToday);

        _deliveryStatus[eventId] = new EventDeliveryStatus(
            eventId,
            "Delivered",
            1,
            DateTime.UtcNow,
            null);

        System.Threading.Interlocked.Increment(ref _eventsDeliveredToday);

        return await Task.FromResult(new EventPublishResult(
            true,
            eventId,
            "Event published successfully",
            DateTime.UtcNow));
    }

    public async Task<EventPublishResult> PublishBatchAsync(IEnumerable<EventGridEvent> events)
    {
        var eventList = events.ToList();
        _logger.LogInformation("Publishing batch of {Count} events", eventList.Count);

        foreach (var evt in eventList)
        {
            await PublishEventAsync(evt);
        }

        return new EventPublishResult(
            true,
            Guid.NewGuid().ToString(),
            $"Batch of {eventList.Count} events published successfully",
            DateTime.UtcNow);
    }

    public Task<EventSubscription> CreateSubscriptionAsync(SubscriptionRequest request)
    {
        _logger.LogInformation("Creating subscription {Name} for topic {Topic}",
            request.Name, request.TopicName);

        var subscription = new EventSubscription(
            Guid.NewGuid().ToString(),
            request.Name,
            request.TopicName,
            request.EndpointUrl,
            request.EndpointType,
            request.IncludedEventTypes,
            "Succeeded",
            DateTime.UtcNow);

        _subscriptions[subscription.Id] = subscription;
        return Task.FromResult(subscription);
    }

    public Task<EventSubscription> GetSubscriptionAsync(string subscriptionId)
    {
        _subscriptions.TryGetValue(subscriptionId, out var subscription);
        return Task.FromResult(subscription!);
    }

    public Task<IEnumerable<EventSubscription>> ListSubscriptionsAsync(string topicName)
    {
        var subscriptions = _subscriptions.Values
            .Where(s => s.TopicName == topicName)
            .AsEnumerable();
        return Task.FromResult(subscriptions);
    }

    public Task<bool> DeleteSubscriptionAsync(string subscriptionId)
    {
        _logger.LogInformation("Deleting subscription {SubscriptionId}", subscriptionId);
        return Task.FromResult(_subscriptions.TryRemove(subscriptionId, out _));
    }

    public Task<TopicInfo> CreateTopicAsync(TopicRequest request)
    {
        _logger.LogInformation("Creating topic {Name} in location {Location}",
            request.Name, request.Location);

        var topic = new TopicInfo(
            Guid.NewGuid().ToString(),
            request.Name,
            $"https://{request.Name}.{request.Location}.eventgrid.azure.net/api/events",
            request.Location,
            "Succeeded",
            DateTime.UtcNow);

        _topics[topic.Name] = topic;
        return Task.FromResult(topic);
    }

    public Task<TopicInfo> GetTopicAsync(string topicName)
    {
        _topics.TryGetValue(topicName, out var topic);
        return Task.FromResult(topic!);
    }

    public Task<IEnumerable<TopicInfo>> ListTopicsAsync()
    {
        return Task.FromResult(_topics.Values.AsEnumerable());
    }

    public Task<bool> DeleteTopicAsync(string topicName)
    {
        _logger.LogInformation("Deleting topic {TopicName}", topicName);
        return Task.FromResult(_topics.TryRemove(topicName, out _));
    }

    public Task<EventDeliveryStatus> GetDeliveryStatusAsync(string eventId)
    {
        _deliveryStatus.TryGetValue(eventId, out var status);
        return Task.FromResult(status ?? new EventDeliveryStatus(eventId, "Unknown", 0, null, "Event not found"));
    }

    public Task<IEnumerable<DeadLetterEvent>> GetDeadLetterEventsAsync(string subscriptionId)
    {
        var events = _deadLetterEvents.Values
            .Where(e => true) // Filter by subscription if needed
            .AsEnumerable();
        return Task.FromResult(events);
    }

    public async Task<bool> ReplayDeadLetterEventAsync(string eventId)
    {
        _logger.LogInformation("Replaying dead letter event {EventId}", eventId);

        if (_deadLetterEvents.TryRemove(eventId, out var deadLetter))
        {
            var evt = new EventGridEvent(
                deadLetter.EventId,
                deadLetter.EventType,
                deadLetter.Subject,
                deadLetter.Data,
                DateTime.UtcNow,
                "1.0",
                "replay");

            await PublishEventAsync(evt);
            return true;
        }

        return false;
    }

    public Task<EventGridHealth> GetHealthAsync()
    {
        return Task.FromResult(new EventGridHealth(
            true,
            _topics.Count,
            _subscriptions.Count,
            _eventsPublishedToday,
            _eventsDeliveredToday,
            _deadLetterEvents.Count));
    }
}
