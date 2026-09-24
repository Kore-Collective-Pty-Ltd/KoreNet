using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public interface IBlockchainService
{
    Task<List<BlockchainTransaction>> GetTransactionsAsync(string network);
    Task<BlockchainTransaction?> SendTransactionAsync(string network, string fromAddress, string toAddress, decimal amount);
    Task<decimal> GetBalanceAsync(string network, string address);
    Task<int> GetConfirmationsAsync(string network, string transactionHash);
    Task<List<string>> GetSupportedNetworksAsync();
}
