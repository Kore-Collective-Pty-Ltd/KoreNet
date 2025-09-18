using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Compliance
{
    public interface IRwaCalculator
    {
        Task<decimal> GetBetaAsync(string assetType, string jurisdiction, CancellationToken ct = default);
    }

    public class RwaCalculatorStub : IRwaCalculator
    {
        public Task<decimal> GetBetaAsync(string assetType, string jurisdiction, System.Threading.CancellationToken ct = default)
        {
            return Task.FromResult(0.5m);
        }
    }
}
