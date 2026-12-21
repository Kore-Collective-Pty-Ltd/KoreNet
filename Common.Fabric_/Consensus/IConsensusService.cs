using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Consensus
{
    public interface IConsensusService
    {
        Task<decimal> GetQceFactorAsync(CancellationToken ct = default);
    }
}
