using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public class BlockchainService : IBlockchainService
{
    private readonly IKoreNetApiService _apiService;
    private readonly List<string> _supportedNetworks = new()
    {
        "Bitcoin",
        "Ethereum",
        "Tron",
        "Polygon",
        "BSC",
        "Solana"
    };

    public BlockchainService(IKoreNetApiService apiService)
    {
        _apiService = apiService;
    }

    public async Task<List<BlockchainTransaction>> GetTransactionsAsync(string network)
    {
        var response = await _apiService.GetBlockchainTransactionsAsync(network);
        return response.Success && response.Data != null ? response.Data : new List<BlockchainTransaction>();
    }

    public async Task<BlockchainTransaction?> SendTransactionAsync(string network, string fromAddress, string toAddress, decimal amount)
    {
        return await Task.FromResult<BlockchainTransaction?>(null);
    }

    public async Task<decimal> GetBalanceAsync(string network, string address)
    {
        return await Task.FromResult(0m);
    }

    public async Task<int> GetConfirmationsAsync(string network, string transactionHash)
    {
        return await Task.FromResult(0);
    }

    public async Task<List<string>> GetSupportedNetworksAsync()
    {
        return await Task.FromResult(_supportedNetworks);
    }
}
