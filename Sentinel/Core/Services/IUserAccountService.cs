using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IUserAccountService
{
    Task<UserAccount> GetUserAccountAsync(string userId);
    Task<UserAccount> CreateUserAccountAsync(string userId, string username, string email);
    Task<bool> CreditAccountAsync(string userId, decimal amount, string currency, string paymentId, string transactionHash, bool isSimulated = false);
    Task<bool> DebitAccountAsync(string userId, decimal amount, string currency, string description);
    Task<List<TransactionRecord>> GetTransactionHistoryAsync(string userId);
    Task<decimal> GetBalanceAsync(string userId, string currency);
    Task<bool> UpdateTransactionStatusAsync(string transactionId, string status);
}
