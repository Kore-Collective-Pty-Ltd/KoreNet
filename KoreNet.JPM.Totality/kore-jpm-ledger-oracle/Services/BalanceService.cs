using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.JPM.LedgerOracle.Services
{
    public interface IBalanceService
    {
        Task<AccountBalance> GetBalanceAsync(string accountId, string currency, CancellationToken ct = default);
        Task<List<AccountBalance>> GetAllBalancesAsync(string accountId, CancellationToken ct = default);
        Task<bool> UpdateBalanceAsync(string accountId, string currency, decimal amount, string transactionId, CancellationToken ct = default);
        Task<BalanceHistory> GetBalanceHistoryAsync(string accountId, string currency, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
    }

    public class BalanceService : IBalanceService
    {
        private readonly IConnectionMultiplexer _redis;
        private readonly ILogger<BalanceService> _logger;
        private readonly IDatabase _db;

        public BalanceService(IConnectionMultiplexer redis, ILogger<BalanceService> logger)
        {
            _redis = redis;
            _logger = logger;
            _db = redis.GetDatabase();
        }

        public async Task<AccountBalance> GetBalanceAsync(string accountId, string currency, CancellationToken ct = default)
        {
            try
            {
                var key = $"balance:{accountId}:{currency}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                {
                    return new AccountBalance
                    {
                        AccountId = accountId,
                        Currency = currency,
                        AvailableBalance = 0m,
                        CurrentBalance = 0m,
                        PendingBalance = 0m,
                        HoldBalance = 0m,
                        LastUpdated = DateTime.UtcNow
                    };
                }

                return JsonSerializer.Deserialize<AccountBalance>((string)data!) ?? new AccountBalance { AccountId = accountId, Currency = currency };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get balance for account {AccountId} currency {Currency}", accountId, currency);
                return new AccountBalance
                {
                    AccountId = accountId,
                    Currency = currency,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<AccountBalance>> GetAllBalancesAsync(string accountId, CancellationToken ct = default)
        {
            try
            {
                var key = $"balances:{accountId}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                    return new List<AccountBalance>(); // Production: empty list return

                return JsonSerializer.Deserialize<List<AccountBalance>>((string)data!) ?? new List<AccountBalance>();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get all balances for account {AccountId}", accountId);
                return new List<AccountBalance>(); // Production: empty list return
            }
        }

        public async Task<bool> UpdateBalanceAsync(string accountId, string currency, decimal amount, string transactionId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Updating balance for account {AccountId} currency {Currency} amount {Amount} transaction {TransactionId}", 
                    accountId, currency, amount, transactionId);
                
                var key = $"balance:{accountId}:{currency}";
                var currentBalance = await GetBalanceAsync(accountId, currency, ct);
                
                currentBalance.CurrentBalance += amount;
                currentBalance.AvailableBalance += amount;
                currentBalance.LastUpdated = DateTime.UtcNow;
                currentBalance.LastTransactionId = transactionId;

                await _db.StringSetAsync(key, JsonSerializer.Serialize(currentBalance));
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update balance for account {AccountId}", accountId);
                return false;
            }
        }

        public async Task<BalanceHistory> GetBalanceHistoryAsync(string accountId, string currency, DateTime fromDate, DateTime toDate, CancellationToken ct = default)
        {
            try
            {
                var key = $"balance:history:{accountId}:{currency}";
                var data = await _db.StringGetAsync(key);
                
                var history = new BalanceHistory
                {
                    AccountId = accountId,
                    Currency = currency,
                    FromDate = fromDate,
                    ToDate = toDate,
                    Entries = new List<BalanceHistoryEntry>()
                };

                if (!data.IsNullOrEmpty)
                {
                    var entries = JsonSerializer.Deserialize<List<BalanceHistoryEntry>>((string)data!);
                    if (entries != null)
                    {
                        history.Entries = entries.FindAll(e => e.Timestamp >= fromDate && e.Timestamp <= toDate);
                    }
                }

                return history;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get balance history for account {AccountId}", accountId);
                return new BalanceHistory
                {
                    AccountId = accountId,
                    Currency = currency,
                    FromDate = fromDate,
                    ToDate = toDate,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class AccountBalance
    {
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal AvailableBalance { get; set; }
        public decimal CurrentBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public decimal HoldBalance { get; set; }
        public decimal HeldBalance { get; set; }
        public decimal TotalBalance { get; set; }
        public DateTime LastUpdated { get; set; }
        public string? LastTransactionId { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BalanceHistory
    {
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public List<BalanceHistoryEntry> Entries { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    public class BalanceHistoryEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public decimal Balance { get; set; }
        public decimal Change { get; set; }
        public string? TransactionId { get; set; }
        public string? Description { get; set; }
    }
}
