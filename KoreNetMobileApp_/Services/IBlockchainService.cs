using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

public interface IBlockchainService
{
    Task<List<BlockchainTransaction>> GetTransactionsAsync(string network, CancellationToken cancellationToken = default);

    /// <summary>
    /// Request a broadcast via the backend signer. A transaction is only
    /// "broadcast" once a real hash comes back; a null/error result means the
    /// status is unknown and must be queried, not assumed sent.
    /// </summary>
    Task<ApiResult<BlockchainTransaction>> SendTransactionAsync(string network, string fromAddress,
        string toAddress, decimal amount, string idempotencyScope, CancellationToken cancellationToken = default);

    Task<int?> GetConfirmationsAsync(string network, string transactionHash,
        CancellationToken cancellationToken = default);
    Task<List<string>> GetSupportedNetworksAsync();
}
