using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public interface IKorePulseService
    {
        Task EmitEventAsync(string eventType, object payload, CancellationToken ct = default);
        Task EmitEventAsync(string eventType, string correlationId, object payload, CancellationToken ct = default);
    }
}
