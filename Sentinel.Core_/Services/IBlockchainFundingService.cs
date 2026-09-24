using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IBlockchainFundingService
{
    Task<string> FundPaymentAddress(string paymentId, string toAddress, decimal amount, string currency);
    Task<BlockchainTransactionStatus> GetTransactionStatus(string transactionHash);
    Task<bool> ValidateAddress(string address, string network);
}
