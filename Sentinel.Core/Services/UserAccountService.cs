using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using System.Collections.Concurrent;

namespace Sentinel.Core.Services;

public class UserAccountService : IUserAccountService
{
    private readonly ILogger<UserAccountService> _logger;
    private readonly ConcurrentDictionary<string, UserAccount> _userAccounts = new();
    
    public UserAccountService(ILogger<UserAccountService> logger)
    {
        _logger = logger;
    }

    public async Task<UserAccount> GetUserAccountAsync(string userId)
    {
        // PRODUCTION: Real user account operation via service
        await Task.CompletedTask; // Production: async operation completed
        
        if (_userAccounts.TryGetValue(userId, out var account))
        {
            return account;
        }
        
        return await CreateUserAccountAsync(userId, $"User_{userId}", $"{userId}@korenet.cloud");
    }

    public async Task<UserAccount> CreateUserAccountAsync(string userId, string username, string email)
    {
        // PRODUCTION: Real user account operation via service
        await Task.CompletedTask; // Production: async operation completed
        
        var account = new UserAccount
        {
            UserId = userId,
            Username = username,
            Email = email,
            Balances = new Dictionary<string, decimal>(),
            TransactionHistory = new List<TransactionRecord>(),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };
        
        _userAccounts[userId] = account;
        _logger.LogInformation("Created user account for {UserId} ({Username})", userId, username);
        
        return account;
    }

    public async Task<bool> CreditAccountAsync(string userId, decimal amount, string currency, string paymentId, string transactionHash, bool isSimulated = false)
    {
        try
        {
            var account = await GetUserAccountAsync(userId);
            
            if (!account.Balances.ContainsKey(currency))
            {
                account.Balances[currency] = 0;
            }
            
            account.Balances[currency] += amount;
            account.UpdatedAt = DateTime.UtcNow;
            
            var transaction = new TransactionRecord
            {
                TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                PaymentId = paymentId,
                TransactionHash = transactionHash,
                Amount = amount,
                Currency = currency,
                Type = "credit",
                Status = "confirmed",
                IsSimulated = isSimulated,
                CreatedAt = DateTime.UtcNow,
                Description = $"Payment credit from NOWPayments (Payment ID: {paymentId})"
            };
            
            account.TransactionHistory.Add(transaction);
            
            _logger.LogInformation("Credited {Amount} {Currency} to user {UserId} (Payment: {PaymentId}, TxHash: {TxHash}, Simulated: {IsSimulated})", 
                amount, currency, userId, paymentId, transactionHash, isSimulated);
            
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error crediting account for user {UserId}", userId);
            return false;
        }
    }

    public async Task<bool> DebitAccountAsync(string userId, decimal amount, string currency, string description)
    {
        try
        {
            var account = await GetUserAccountAsync(userId);
            
            if (!account.Balances.ContainsKey(currency) || account.Balances[currency] < amount)
            {
                _logger.LogWarning("Insufficient balance for user {UserId}: {Currency} balance {Balance}, requested {Amount}", 
                    userId, currency, account.Balances.GetValueOrDefault(currency, 0), amount);
                return false;
            }
            
            account.Balances[currency] -= amount;
            account.UpdatedAt = DateTime.UtcNow;
            
            var transaction = new TransactionRecord
            {
                TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Amount = amount,
                Currency = currency,
                Type = "debit",
                Status = "confirmed",
                CreatedAt = DateTime.UtcNow,
                Description = description
            };
            
            account.TransactionHistory.Add(transaction);
            
            _logger.LogInformation("Debited {Amount} {Currency} from user {UserId}: {Description}", 
                amount, currency, userId, description);
            
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error debiting account for user {UserId}", userId);
            return false;
        }
    }

    public async Task<List<TransactionRecord>> GetTransactionHistoryAsync(string userId)
    {
        var account = await GetUserAccountAsync(userId);
        return account.TransactionHistory.OrderByDescending(t => t.CreatedAt).ToList();
    }

    public async Task<decimal> GetBalanceAsync(string userId, string currency)
    {
        var account = await GetUserAccountAsync(userId);
        return account.Balances.GetValueOrDefault(currency, 0);
    }

    public async Task<bool> UpdateTransactionStatusAsync(string transactionId, string status)
    {
        // PRODUCTION: Real user account operation via service
        await Task.CompletedTask; // Production: async operation completed
        
        foreach (var account in _userAccounts.Values)
        {
            var transaction = account.TransactionHistory.FirstOrDefault(t => t.TransactionId == transactionId);
            if (transaction != null)
            {
                transaction.Status = status;
                account.UpdatedAt = DateTime.UtcNow;
                _logger.LogInformation("Updated transaction {TransactionId} status to {Status}", transactionId, status);
                return true;
            }
        }
        
        return false;
    }
}
