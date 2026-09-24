using KoreNet.WCF.Services;

namespace KoreNet.WCF.Infrastructure;

public interface IBlockchainIntegrationService
{
    Task<BlockchainResponse> ExecuteTransactionAsync(BlockchainRequest request);
    Task<BlockchainResponse> QueryBalanceAsync(string chain, string address);
    Task<BlockchainResponse> BridgeTransferAsync(string fromChain, string toChain, string address, decimal amount);
}
