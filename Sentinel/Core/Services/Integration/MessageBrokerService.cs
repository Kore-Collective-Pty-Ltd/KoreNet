using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services.Integration;

public class MessageBrokerService : IMessageBrokerService
{
    private readonly ILogger<MessageBrokerService> _logger;
    private readonly Dictionary<string, List<object>> _topics = new();

    public MessageBrokerService(ILogger<MessageBrokerService> logger)
    {
        _logger = logger;
    }

    public Task PublishAsync<T>(string topic, T message, MessageOptions? options = null, CancellationToken cancellationToken = default)
    {
        if (!_topics.ContainsKey(topic))
        {
            _topics[topic] = new List<object>();
        }
        
        _topics[topic].Add(message!);
        _logger.LogDebug("Published message to topic {Topic}", topic);
        return Task.CompletedTask;
    }

    public Task PublishBatchAsync<T>(string topic, IEnumerable<T> messages, MessageOptions? options = null, CancellationToken cancellationToken = default)
    {
        foreach (var message in messages)
        {
            PublishAsync(topic, message, options, cancellationToken).Wait();
        }
        return Task.CompletedTask;
    }

    public Task<Models.ISubscription> SubscribeAsync<T>(string topic, Func<T, MessageContext, Task> handler, SubscriptionOptions? options = null, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Subscribed to topic {Topic}", topic);
        return Task.FromResult<Models.ISubscription>(new Subscription(topic));
    }

    public Task<MessagePublishResult> PublishWithConfirmationAsync<T>(string topic, T message, MessageOptions? options = null, CancellationToken cancellationToken = default)
    {
        PublishAsync(topic, message, options, cancellationToken).Wait();
        return Task.FromResult(new MessagePublishResult
        {
            MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Published = true,
            PublishedAt = DateTime.UtcNow
        }); // Production: sync result wrapped
    }

    public Task<IEnumerable<Message<T>>> PeekMessagesAsync<T>(string topic, int count = 10, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(Enumerable.Empty<Message<T>>());
    }

    public Task CreateTopicAsync(TopicDefinition topic, CancellationToken cancellationToken = default)
    {
        _topics[topic.TopicName] = new List<object>();
        return Task.CompletedTask;
    }

    public Task DeleteTopicAsync(string topic, CancellationToken cancellationToken = default)
    {
        _topics.Remove(topic);
        return Task.CompletedTask;
    }

    public Task<TopicInfo> GetTopicInfoAsync(string topic, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new TopicInfo
        {
            TopicName = topic,
            MessageCount = _topics.ContainsKey(topic) ? _topics[topic].Count : 0,
            CreatedAt = DateTime.UtcNow
        });
    }

    private class Subscription : Models.ISubscription
    {
        public Subscription(string topic)
        {
            SubscriptionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            Topic = topic;
        }

        public string SubscriptionId { get; }
        public string Topic { get; }

        public void Dispose()
        {
        }
    }
}
