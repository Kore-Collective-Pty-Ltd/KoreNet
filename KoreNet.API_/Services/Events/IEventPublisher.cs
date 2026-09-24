using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Messaging
{
    public interface IEventPublisher
    {
        Task PublishAsync(string topic, object payload, CancellationToken ct = default);
        Task<bool> HealthAsync(CancellationToken ct = default);
    }
}
