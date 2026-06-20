using System;
using System.Threading.Tasks;

namespace Common.Fabric.Messaging
{
    public interface IMessageBus
    {
        Task PublishAsync<T>(string topic, T message);
        Task<T?> RequestAsync<T>(string topic, object request) where T : class;
        Task SubscribeAsync<T>(string topic, Func<T, Task> handler);
        Task PublishVaultOperationAsync(string vaultId, string operation, object data);
        Task PublishSecurityEventAsync(string eventType, object data);
    }
}
