using System.Threading;
using System.Threading.Tasks;

namespace BlockchainMonitor.Module.Services
{
    public interface ICreditProcessorService
    {
        Task<CreditResult> CreditUserAsync(BlockchainTransaction transaction, CancellationToken cancellationToken);
    }
}
