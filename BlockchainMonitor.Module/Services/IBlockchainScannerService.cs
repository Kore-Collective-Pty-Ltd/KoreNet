using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace BlockchainMonitor.Module.Services
{
    public interface IBlockchainScannerService
    {
        Task<List<BlockchainTransaction>> GetUncreditedTransactionsAsync(
            string currency, 
            int confirmationsRequired,
            CancellationToken cancellationToken);
    }
}
