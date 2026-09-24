using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services.Integration;

public interface IMessageBrokerService
{
    Task PublishAsync<T>(string topic, T message, MessageOptions? options = null, CancellationToken cancellationToken = default);
    Task PublishBatchAsync<T>(string topic, IEnumerable<T> messages, MessageOptions? options = null, CancellationToken cancellationToken = default);
    Task<Models.ISubscription> SubscribeAsync<T>(string topic, Func<T, MessageContext, Task> handler, SubscriptionOptions? options = null, CancellationToken cancellationToken = default);
    Task<MessagePublishResult> PublishWithConfirmationAsync<T>(string topic, T message, MessageOptions? options = null, CancellationToken cancellationToken = default);
    Task<IEnumerable<Message<T>>> PeekMessagesAsync<T>(string topic, int count = 10, CancellationToken cancellationToken = default);
    Task CreateTopicAsync(TopicDefinition topic, CancellationToken cancellationToken = default);
    Task DeleteTopicAsync(string topic, CancellationToken cancellationToken = default);
    Task<TopicInfo> GetTopicInfoAsync(string topic, CancellationToken cancellationToken = default);
}

public class MessageOptions
{
    public Dictionary<string, string> Headers { get; set; } = new();
    public int Priority { get; set; }
}

public class MessageContext
{
    public string MessageId { get; set; } = string.Empty;
    public DateTime ReceivedAt { get; set; }
}

public class SubscriptionOptions
{
    public int MaxConcurrency { get; set; } = 1;
    public bool AutoAcknowledge { get; set; } = true;
}

public class MessagePublishResult
{
    public string MessageId { get; set; } = string.Empty;
    public bool Published { get; set; }
    public DateTime PublishedAt { get; set; }
}
