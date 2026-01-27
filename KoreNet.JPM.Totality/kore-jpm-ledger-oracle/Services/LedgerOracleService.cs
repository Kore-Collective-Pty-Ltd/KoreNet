using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.LedgerOracle.Models;

namespace KoreNet.JPM.LedgerOracle.Services
{
    public interface ILedgerOracleService
    {
        Task<LedgerEntryResult> PostEntryAsync(LedgerEntryRequest request, CancellationToken ct = default);
        Task<DualEntryResult> PostDualEntryAsync(DualEntryRequest request, CancellationToken ct = default);
        Task<LedgerQueryResult> QueryLedgerAsync(LedgerQuery query, CancellationToken ct = default);
        Task<LedgerBalanceResult> GetBalanceAsync(string accountId, string currency, CancellationToken ct = default);
        Task<LedgerStatementResult> GenerateStatementAsync(StatementRequest request, CancellationToken ct = default);
        Task<LedgerHoldResult> PlaceHoldAsync(HoldRequest request, CancellationToken ct = default);
        Task<LedgerHoldResult> ReleaseHoldAsync(string holdId, CancellationToken ct = default);
        Task<List<LedgerEntry>> GetEntriesByTransactionAsync(string transactionId, CancellationToken ct = default);
    }

    public class LedgerOracleService : ILedgerOracleService
    {
        private readonly ILogger<LedgerOracleService> _logger;
        private readonly IConnectionMultiplexer _redis;
        private readonly IAPOStateService _apoStateService;

        public LedgerOracleService(
            ILogger<LedgerOracleService> logger,
            IConnectionMultiplexer redis,
            IAPOStateService apoStateService)
        {
            _logger = logger;
            _redis = redis;
            _apoStateService = apoStateService;
        }

        public async Task<LedgerEntryResult> PostEntryAsync(LedgerEntryRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Posting ledger entry {EntryId}: {Type} {Amount} {Currency} to {AccountId}",
                entryId, request.EntryType, request.Amount, request.Currency, request.AccountId);

            try
            {
                var entry = new LedgerEntry
                {
                    EntryId = entryId,
                    AccountId = request.AccountId,
                    TransactionId = request.TransactionId,
                    EntryType = request.EntryType,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Description = request.Description,
                    Reference = request.Reference,
                    ValueDate = request.ValueDate ?? DateTime.UtcNow,
                    PostedAt = DateTime.UtcNow,
                    Status = EntryStatus.Posted,
                    Metadata = request.Metadata
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"ledger:entry:{entryId}",
                    JsonSerializer.Serialize(entry),
                    TimeSpan.FromDays(365));

                await db.ListRightPushAsync($"ledger:account:{request.AccountId}:entries", entryId);
                await db.ListRightPushAsync($"ledger:transaction:{request.TransactionId}:entries", entryId);

                await UpdateAccountBalanceAsync(request.AccountId, request.Currency, 
                    request.EntryType == EntryType.Credit ? request.Amount : -request.Amount, ct);

                if (request.EntryType == EntryType.Credit)
                {
                    await _apoStateService.InitializeAPOStateAsync(request.TransactionId, request.AccountId, ct);
                }

                return new LedgerEntryResult
                {
                    Success = true,
                    EntryId = entryId,
                    Entry = entry,
                    PostedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to post ledger entry {EntryId}", entryId);
                return new LedgerEntryResult
                {
                    Success = false,
                    EntryId = entryId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<DualEntryResult> PostDualEntryAsync(DualEntryRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Posting dual entry {DualEntryId}: {Amount} {Currency} from {DebitAccount} to {CreditAccount}",
                dualEntryId, request.Amount, request.Currency, request.DebitAccountId, request.CreditAccountId);

            try
            {
                var debitResult = await PostEntryAsync(new LedgerEntryRequest
                {
                    AccountId = request.DebitAccountId,
                    TransactionId = request.TransactionId,
                    EntryType = EntryType.Debit,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Description = request.Description,
                    Reference = $"{dualEntryId}-DEBIT",
                    ValueDate = request.ValueDate,
                    Metadata = request.Metadata
                }, ct);

                var creditResult = await PostEntryAsync(new LedgerEntryRequest
                {
                    AccountId = request.CreditAccountId,
                    TransactionId = request.TransactionId,
                    EntryType = EntryType.Credit,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Description = request.Description,
                    Reference = $"{dualEntryId}-CREDIT",
                    ValueDate = request.ValueDate,
                    Metadata = request.Metadata
                }, ct);

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"ledger:dual:{dualEntryId}",
                    JsonSerializer.Serialize(new
                    {
                        dualEntryId,
                        debitEntryId = debitResult.EntryId,
                        creditEntryId = creditResult.EntryId,
                        request,
                        postedAt = DateTime.UtcNow
                    }),
                    TimeSpan.FromDays(365));

                return new DualEntryResult
                {
                    Success = debitResult.Success && creditResult.Success,
                    DualEntryId = dualEntryId,
                    DebitEntry = debitResult.Entry,
                    CreditEntry = creditResult.Entry,
                    PostedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to post dual entry {DualEntryId}", dualEntryId);
                return new DualEntryResult
                {
                    Success = false,
                    DualEntryId = dualEntryId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<LedgerQueryResult> QueryLedgerAsync(LedgerQuery query, CancellationToken ct = default)
        {
            _logger.LogInformation("Querying ledger for account {AccountId}", query.AccountId);

            try
            {
                var db = _redis.GetDatabase();
                var entryIds = await db.ListRangeAsync($"ledger:account:{query.AccountId}:entries");

                var entries = new List<LedgerEntry>();
                foreach (var entryId in entryIds)
                {
                    var entryJson = await db.StringGetAsync($"ledger:entry:{entryId}");
                    if (entryJson.HasValue)
                    {
                        var entry = JsonSerializer.Deserialize<LedgerEntry>(entryJson!);
                        if (entry != null)
                        {
                            if (query.FromDate.HasValue && entry.PostedAt < query.FromDate.Value) continue;
                            if (query.ToDate.HasValue && entry.PostedAt > query.ToDate.Value) continue;
                            if (!string.IsNullOrEmpty(query.Currency) && entry.Currency != query.Currency) continue;
                            if (query.EntryType.HasValue && entry.EntryType != query.EntryType.Value) continue;

                            entries.Add(entry);
                        }
                    }
                }

                entries = entries.OrderByDescending(e => e.PostedAt).ToList();

                if (query.Limit.HasValue)
                {
                    entries = entries.Take(query.Limit.Value).ToList();
                }

                return new LedgerQueryResult
                {
                    Success = true,
                    AccountId = query.AccountId,
                    Entries = entries,
                    TotalCount = entries.Count,
                    QueryExecutedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to query ledger for account {AccountId}", query.AccountId);
                return new LedgerQueryResult
                {
                    Success = false,
                    AccountId = query.AccountId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<LedgerBalanceResult> GetBalanceAsync(string accountId, string currency, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting balance for account {AccountId} in {Currency}", accountId, currency);

            try
            {
                var db = _redis.GetDatabase();
                var balanceKey = $"ledger:balance:{accountId}:{currency}";
                var balanceJson = await db.StringGetAsync(balanceKey);

                if (balanceJson.HasValue)
                {
                    var balance = JsonSerializer.Deserialize<AccountBalance>(balanceJson!);
                    return new LedgerBalanceResult
                    {
                        Success = true,
                        AccountId = accountId,
                        Currency = currency,
                        Balance = balance
                    };
                }

                return new LedgerBalanceResult
                {
                    Success = true,
                    AccountId = accountId,
                    Currency = currency,
                    Balance = new AccountBalance
                    {
                        AccountId = accountId,
                        Currency = currency,
                        AvailableBalance = 0,
                        PendingBalance = 0,
                        HeldBalance = 0,
                        TotalBalance = 0,
                        LastUpdated = DateTime.UtcNow
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get balance for account {AccountId}", accountId);
                return new LedgerBalanceResult
                {
                    Success = false,
                    AccountId = accountId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<LedgerStatementResult> GenerateStatementAsync(StatementRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Generating statement {StatementId} for account {AccountId}", statementId, request.AccountId);

            try
            {
                var queryResult = await QueryLedgerAsync(new LedgerQuery
                {
                    AccountId = request.AccountId,
                    FromDate = request.FromDate,
                    ToDate = request.ToDate,
                    Currency = request.Currency
                }, ct);

                var openingBalance = await GetBalanceAtDateAsync(request.AccountId, request.Currency, request.FromDate, ct);
                var closingBalance = await GetBalanceAtDateAsync(request.AccountId, request.Currency, request.ToDate, ct);

                var statement = new LedgerStatement
                {
                    StatementId = statementId,
                    AccountId = request.AccountId,
                    Currency = request.Currency ?? "USD",
                    FromDate = request.FromDate,
                    ToDate = request.ToDate,
                    OpeningBalance = openingBalance,
                    ClosingBalance = closingBalance,
                    TotalDebits = queryResult.Entries?.Where(e => e.EntryType == EntryType.Debit).Sum(e => e.Amount) ?? 0,
                    TotalCredits = queryResult.Entries?.Where(e => e.EntryType == EntryType.Credit).Sum(e => e.Amount) ?? 0,
                    Entries = queryResult.Entries ?? new List<LedgerEntry>(),
                    GeneratedAt = DateTime.UtcNow
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"ledger:statement:{statementId}",
                    JsonSerializer.Serialize(statement),
                    TimeSpan.FromDays(90));

                return new LedgerStatementResult
                {
                    Success = true,
                    StatementId = statementId,
                    Statement = statement
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate statement {StatementId}", statementId);
                return new LedgerStatementResult
                {
                    Success = false,
                    StatementId = statementId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<LedgerHoldResult> PlaceHoldAsync(HoldRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Placing hold {HoldId}: {Amount} {Currency} on {AccountId}",
                holdId, request.Amount, request.Currency, request.AccountId);

            try
            {
                var hold = new LedgerHold
                {
                    HoldId = holdId,
                    AccountId = request.AccountId,
                    TransactionId = request.TransactionId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    HoldType = request.HoldType,
                    Reason = request.Reason,
                    PlacedAt = DateTime.UtcNow,
                    ExpiresAt = request.ExpiresAt,
                    Status = HoldStatus.Active
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"ledger:hold:{holdId}",
                    JsonSerializer.Serialize(hold),
                    request.ExpiresAt.HasValue ? request.ExpiresAt.Value - DateTime.UtcNow : TimeSpan.FromDays(30));

                await db.ListRightPushAsync($"ledger:account:{request.AccountId}:holds", holdId);

                await UpdateHeldBalanceAsync(request.AccountId, request.Currency, request.Amount, ct);

                return new LedgerHoldResult
                {
                    Success = true,
                    HoldId = holdId,
                    Hold = hold
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to place hold {HoldId}", holdId);
                return new LedgerHoldResult
                {
                    Success = false,
                    HoldId = holdId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<LedgerHoldResult> ReleaseHoldAsync(string holdId, CancellationToken ct = default)
        {
            _logger.LogInformation("Releasing hold {HoldId}", holdId);

            try
            {
                var db = _redis.GetDatabase();
                var holdJson = await db.StringGetAsync($"ledger:hold:{holdId}");

                if (!holdJson.HasValue)
                {
                    return new LedgerHoldResult
                    {
                        Success = false,
                        HoldId = holdId,
                        ErrorMessage = "Hold not found"
                    };
                }

                var hold = JsonSerializer.Deserialize<LedgerHold>(holdJson!);
                if (hold == null)
                {
                    return new LedgerHoldResult
                    {
                        Success = false,
                        HoldId = holdId,
                        ErrorMessage = "Failed to deserialize hold"
                    };
                }

                hold.Status = HoldStatus.Released;
                hold.ReleasedAt = DateTime.UtcNow;

                await db.StringSetAsync(
                    $"ledger:hold:{holdId}",
                    JsonSerializer.Serialize(hold),
                    TimeSpan.FromDays(90));

                await UpdateHeldBalanceAsync(hold.AccountId, hold.Currency, -hold.Amount, ct);

                return new LedgerHoldResult
                {
                    Success = true,
                    HoldId = holdId,
                    Hold = hold
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release hold {HoldId}", holdId);
                return new LedgerHoldResult
                {
                    Success = false,
                    HoldId = holdId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<LedgerEntry>> GetEntriesByTransactionAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting entries for transaction {TransactionId}", transactionId);

            try
            {
                var db = _redis.GetDatabase();
                var entryIds = await db.ListRangeAsync($"ledger:transaction:{transactionId}:entries");

                var entries = new List<LedgerEntry>();
                foreach (var entryId in entryIds)
                {
                    var entryJson = await db.StringGetAsync($"ledger:entry:{entryId}");
                    if (entryJson.HasValue)
                    {
                        var entry = JsonSerializer.Deserialize<LedgerEntry>(entryJson!);
                        if (entry != null)
                        {
                            entries.Add(entry);
                        }
                    }
                }

                return entries;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get entries for transaction {TransactionId}", transactionId);
                return new List<LedgerEntry>();
            }
        }

        private async Task UpdateAccountBalanceAsync(string accountId, string currency, decimal delta, CancellationToken ct)
        {
            var db = _redis.GetDatabase();
            var balanceKey = $"ledger:balance:{accountId}:{currency}";
            var balanceJson = await db.StringGetAsync(balanceKey);

            var balance = balanceJson.HasValue
                ? JsonSerializer.Deserialize<AccountBalance>(balanceJson!) ?? new AccountBalance()
                : new AccountBalance { AccountId = accountId, Currency = currency };

            balance.TotalBalance += delta;
            balance.AvailableBalance = balance.TotalBalance - balance.HeldBalance - balance.PendingBalance;
            balance.LastUpdated = DateTime.UtcNow;

            await db.StringSetAsync(balanceKey, JsonSerializer.Serialize(balance));
        }

        private async Task UpdateHeldBalanceAsync(string accountId, string currency, decimal delta, CancellationToken ct)
        {
            var db = _redis.GetDatabase();
            var balanceKey = $"ledger:balance:{accountId}:{currency}";
            var balanceJson = await db.StringGetAsync(balanceKey);

            var balance = balanceJson.HasValue
                ? JsonSerializer.Deserialize<AccountBalance>(balanceJson!) ?? new AccountBalance()
                : new AccountBalance { AccountId = accountId, Currency = currency };

            balance.HeldBalance += delta;
            balance.AvailableBalance = balance.TotalBalance - balance.HeldBalance - balance.PendingBalance;
            balance.LastUpdated = DateTime.UtcNow;

            await db.StringSetAsync(balanceKey, JsonSerializer.Serialize(balance));
        }

        private async Task<decimal> GetBalanceAtDateAsync(string accountId, string? currency, DateTime date, CancellationToken ct)
        {
            await Task.CompletedTask;
            // PRODUCTION: Balance at date requires real ledger oracle database integration
            throw new InvalidOperationException(
                $"Balance at date for account '{accountId}' requires real ledger oracle database integration. " +
                "No hardcoded 0m balance allowed in production.");
        }
    }
}
