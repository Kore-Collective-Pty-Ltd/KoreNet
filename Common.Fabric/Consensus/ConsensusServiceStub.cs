using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Consensus
{
    public class ConsensusServiceStub : IConsensusService
    {
        public Task<decimal> GetQceFactorAsync(CancellationToken ct = default)
        {
            return Task.FromResult(0m);
        }
    }
}
