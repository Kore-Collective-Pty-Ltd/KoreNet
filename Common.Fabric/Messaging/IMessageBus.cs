using System;
using System.Threading.Tasks;

namespace Common.Fabric.Messaging
{
    public interface IMessageBus
    {
        Task PublishAsync<T>(string topic, T message);

        /// <summary>
        /// Publishes with a caller-supplied, stable broker message id so a retried publish of the same
        /// event can be dropped by Service Bus duplicate detection. Implementations without a broker
        /// message id fall back to <see cref="PublishAsync{T}(string, T)"/>.
        /// </summary>
        Task PublishAsync<T>(string topic, T message, string messageId) => PublishAsync(topic, message);

        /// <summary>
        /// Publishes and reports whether the broker actually accepted the message. Unlike
        /// <see cref="PublishAsync{T}(string, T, string)"/>, implementations that silently skip
        /// delivery (e.g. missing-topic tolerance) must return <c>false</c> so callers cannot
        /// mistake a skipped publish for broker acceptance. Default: delegating to the
        /// id-accepting overload and reporting success when it does not throw.
        /// </summary>
        /// <returns><c>true</c> if the message was handed to the broker; <c>false</c> if it was skipped.</returns>
        async Task<bool> TryPublishAsync<T>(string topic, T message, string? messageId = null)
        {
            if (string.IsNullOrWhiteSpace(messageId))
                await PublishAsync(topic, message);
            else
                await PublishAsync(topic, message, messageId);
            return true;
        }

        Task<T?> RequestAsync<T>(string topic, object request) where T : class;
        Task SubscribeAsync<T>(string topic, Func<T, Task> handler);

        /// <summary>
        /// Subscribes to a Service Bus topic via a named subscription. Unlike
        /// <see cref="SubscribeAsync{T}"/> (queue semantics on the entity name),
        /// this consumes topic messages through a durable subscription so
        /// multiple independent consumers each receive every message.
        /// </summary>
        Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler);
        Task PublishVaultOperationAsync(string vaultId, string operation, object data);
        Task PublishSecurityEventAsync(string eventType, object data);
    }
}
