using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

/// <summary>
/// Blockchain reads and broadcast requests. The app never holds keys and never
/// crafts or signs raw transactions — signing is a backend/HSM concern; the
/// app only submits an authorised instruction and reflects evidence returned.
/// </summary>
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

    public async Task<List<BlockchainTransaction>> GetTransactionsAsync(string network,
        CancellationToken cancellationToken = default)
    {
        var result = await _apiService.GetBlockchainTransactionsAsync(network, cancellationToken);
        return result.Success && result.Data != null ? result.Data : new List<BlockchainTransaction>();
    }

    public Task<ApiResult<BlockchainTransaction>> SendTransactionAsync(string network, string fromAddress,
        string toAddress, decimal amount, string idempotencyScope, CancellationToken cancellationToken = default) =>
        _apiService.SendBlockchainTransactionAsync(network, fromAddress, toAddress, amount,
            idempotencyScope, cancellationToken);

    /// <summary>Null = unknown; the UI must show "confirmations unavailable", not 0.</summary>
    public async Task<int?> GetConfirmationsAsync(string network, string transactionHash,
        CancellationToken cancellationToken = default)
    {
        var result = await _apiService.GetConfirmationsAsync(network, transactionHash, cancellationToken);
        return result.Success ? result.Data : null;
    }

    public Task<List<string>> GetSupportedNetworksAsync() => Task.FromResult(_supportedNetworks);
}
