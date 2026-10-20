using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IBlockchainTransactionService
{
    Task<string> GenerateTransactionHashAsync(string currency, decimal amount, string toAddress);
    Task<BlockchainTransactionStatus> GetTransactionStatusAsync(string transactionHash);
    Task<string> DeliverCoinsViaValidators(string transferId, decimal amount, string currency, string targetAddress);
    Task<string> ExecuteRealBlockchainTransactionAsync(string currency, decimal amount, string toAddress);
    Task<string> ExecuteTestnetTransactionAsync(string currency, decimal amount, string toAddress);
    Task<BlockchainTransferOutcome> TransferAsync(string currency, decimal amount, string toAddress, CancellationToken cancellationToken = default);
    Task<bool> VerifyFinalityAsync(string transactionHash, CancellationToken cancellationToken = default);
}
