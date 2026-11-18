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
        Task<T?> RequestAsync<T>(string topic, object request) where T : class;
        Task SubscribeAsync<T>(string topic, Func<T, Task> handler);
        Task PublishVaultOperationAsync(string vaultId, string operation, object data);
        Task PublishSecurityEventAsync(string eventType, object data);
    }
}
