using System;
using System.Threading.Tasks;

namespace Common.Fabric.Messaging
{
    public interface IMessageBus
    {
        Task PublishAsync<T>(string topic, T message);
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
