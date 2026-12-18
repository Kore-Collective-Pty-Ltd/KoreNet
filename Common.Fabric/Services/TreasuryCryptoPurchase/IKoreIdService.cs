using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public interface IKoreIdService
    {
        Task<string> GenerateKoreIdAsync(string prefix, CancellationToken ct = default);
        Task<bool> ValidateKoreIdAsync(string koreId, CancellationToken ct = default);
    }
}
