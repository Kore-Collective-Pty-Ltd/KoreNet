using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.SimulatorMultiverse.Models;

namespace KoreNet.JPM.SimulatorMultiverse.Services
{
    public interface ISandboxService
    {
        Task<SandboxResult> CreateSandboxAsync(SandboxRequest request, CancellationToken ct = default);
        Task<SandboxResult> GetSandboxAsync(string sandboxId, CancellationToken ct = default);
        Task<SandboxResult> ActivateSandboxAsync(string sandboxId, CancellationToken ct = default);
        Task<SandboxResult> DeactivateSandboxAsync(string sandboxId, CancellationToken ct = default);
        Task<SandboxResult> ResetSandboxAsync(string sandboxId, CancellationToken ct = default);
        Task<SandboxResult> DeleteSandboxAsync(string sandboxId, CancellationToken ct = default);
        Task<List<SandboxSummary>> ListSandboxesAsync(int limit, CancellationToken ct = default);
        Task<SandboxAccountResult> CreateSandboxAccountAsync(string sandboxId, SandboxAccountRequest request, CancellationToken ct = default);
        Task<List<SandboxAccount>> GetSandboxAccountsAsync(string sandboxId, CancellationToken ct = default);
    }

    public class SandboxService : ISandboxService
    {
        private readonly ILogger<SandboxService> _logger;
        private readonly IConnectionMultiplexer _redis;

        public SandboxService(
            ILogger<SandboxService> logger,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _redis = redis;
        }

        public async Task<SandboxResult> CreateSandboxAsync(SandboxRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Creating sandbox {SandboxId}: {Name}", sandboxId, request.Name);

            try
            {
                var sandbox = new Sandbox
                {
                    SandboxId = sandboxId,
                    Name = request.Name,
                    Description = request.Description,
                    Environment = request.Environment ?? SandboxEnvironment.Development,
                    Configuration = request.Configuration ?? new SandboxConfiguration
                    {
                        EnabledPaymentRails = new List<string> { "SWIFT", "Fedwire", "ACH", "RTP" },
                        DefaultCurrency = "USD",
                        MaxTransactionAmount = 100000000m,
                        EnableCompliance = true,
                        EnableAuditLogging = true
                    },
                    Status = SandboxStatus.Created,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = request.CreatedBy ?? "system",
                    ExpiresAt = request.ExpiresAt ?? DateTime.UtcNow.AddDays(30)
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"sandbox:{sandboxId}",
                    JsonSerializer.Serialize(sandbox),
                    sandbox.ExpiresAt - DateTime.UtcNow);

                await db.ListRightPushAsync("sandboxes:all", sandboxId);

                await CreateDefaultSandboxAccountsAsync(sandboxId, ct);

                return new SandboxResult
                {
                    Success = true,
                    SandboxId = sandboxId,
                    Sandbox = sandbox
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create sandbox {SandboxId}", sandboxId);
                return new SandboxResult
                {
                    Success = false,
                    SandboxId = sandboxId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SandboxResult> GetSandboxAsync(string sandboxId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting sandbox {SandboxId}", sandboxId);

            try
            {
                var db = _redis.GetDatabase();
                var sandboxJson = await db.StringGetAsync($"sandbox:{sandboxId}");

                if (!sandboxJson.HasValue)
                {
                    return new SandboxResult
                    {
                        Success = false,
                        SandboxId = sandboxId,
                        ErrorMessage = "Sandbox not found"
                    };
                }

                var sandbox = JsonSerializer.Deserialize<Sandbox>(sandboxJson!);
                return new SandboxResult
                {
                    Success = true,
                    SandboxId = sandboxId,
                    Sandbox = sandbox
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get sandbox {SandboxId}", sandboxId);
                return new SandboxResult
                {
                    Success = false,
                    SandboxId = sandboxId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SandboxResult> ActivateSandboxAsync(string sandboxId, CancellationToken ct = default)
        {
            _logger.LogInformation("Activating sandbox {SandboxId}", sandboxId);

            try
            {
                var result = await GetSandboxAsync(sandboxId, ct);
                if (!result.Success || result.Sandbox == null)
                {
                    return result;
                }

                result.Sandbox.Status = SandboxStatus.Active;
                result.Sandbox.ActivatedAt = DateTime.UtcNow;

                var db = _redis.GetDatabase();
                await db.StringSetAsync($"sandbox:{sandboxId}", JsonSerializer.Serialize(result.Sandbox));

                return new SandboxResult
                {
                    Success = true,
                    SandboxId = sandboxId,
                    Sandbox = result.Sandbox
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to activate sandbox {SandboxId}", sandboxId);
                return new SandboxResult
                {
                    Success = false,
                    SandboxId = sandboxId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SandboxResult> DeactivateSandboxAsync(string sandboxId, CancellationToken ct = default)
        {
            _logger.LogInformation("Deactivating sandbox {SandboxId}", sandboxId);

            try
            {
                var result = await GetSandboxAsync(sandboxId, ct);
                if (!result.Success || result.Sandbox == null)
                {
                    return result;
                }

                result.Sandbox.Status = SandboxStatus.Inactive;
                result.Sandbox.DeactivatedAt = DateTime.UtcNow;

                var db = _redis.GetDatabase();
                await db.StringSetAsync($"sandbox:{sandboxId}", JsonSerializer.Serialize(result.Sandbox));

                return new SandboxResult
                {
                    Success = true,
                    SandboxId = sandboxId,
                    Sandbox = result.Sandbox
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to deactivate sandbox {SandboxId}", sandboxId);
                return new SandboxResult
                {
                    Success = false,
                    SandboxId = sandboxId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SandboxResult> ResetSandboxAsync(string sandboxId, CancellationToken ct = default)
        {
            _logger.LogInformation("Resetting sandbox {SandboxId}", sandboxId);

            try
            {
                var result = await GetSandboxAsync(sandboxId, ct);
                if (!result.Success || result.Sandbox == null)
                {
                    return result;
                }

                var db = _redis.GetDatabase();

                await db.KeyDeleteAsync($"sandbox:{sandboxId}:accounts");
                await db.KeyDeleteAsync($"sandbox:{sandboxId}:simulations");
                await db.KeyDeleteAsync($"sandbox:{sandboxId}:transactions");

                await CreateDefaultSandboxAccountsAsync(sandboxId, ct);

                result.Sandbox.ResetCount = (result.Sandbox.ResetCount ?? 0) + 1;
                result.Sandbox.LastResetAt = DateTime.UtcNow;

                await db.StringSetAsync($"sandbox:{sandboxId}", JsonSerializer.Serialize(result.Sandbox));

                return new SandboxResult
                {
                    Success = true,
                    SandboxId = sandboxId,
                    Sandbox = result.Sandbox
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reset sandbox {SandboxId}", sandboxId);
                return new SandboxResult
                {
                    Success = false,
                    SandboxId = sandboxId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SandboxResult> DeleteSandboxAsync(string sandboxId, CancellationToken ct = default)
        {
            _logger.LogInformation("Deleting sandbox {SandboxId}", sandboxId);

            try
            {
                var db = _redis.GetDatabase();

                await db.KeyDeleteAsync($"sandbox:{sandboxId}");
                await db.KeyDeleteAsync($"sandbox:{sandboxId}:accounts");
                await db.KeyDeleteAsync($"sandbox:{sandboxId}:simulations");
                await db.KeyDeleteAsync($"sandbox:{sandboxId}:transactions");

                await db.ListRemoveAsync("sandboxes:all", sandboxId);

                return new SandboxResult
                {
                    Success = true,
                    SandboxId = sandboxId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to delete sandbox {SandboxId}", sandboxId);
                return new SandboxResult
                {
                    Success = false,
                    SandboxId = sandboxId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<SandboxSummary>> ListSandboxesAsync(int limit, CancellationToken ct = default)
        {
            _logger.LogInformation("Listing sandboxes");

            try
            {
                var db = _redis.GetDatabase();
                var sandboxIds = await db.ListRangeAsync("sandboxes:all", 0, limit - 1);

                var summaries = new List<SandboxSummary>();
                foreach (var sandboxId in sandboxIds)
                {
                    var sandboxJson = await db.StringGetAsync($"sandbox:{sandboxId}");
                    if (sandboxJson.HasValue)
                    {
                        var sandbox = JsonSerializer.Deserialize<Sandbox>(sandboxJson!);
                        if (sandbox != null)
                        {
                            summaries.Add(new SandboxSummary
                            {
                                SandboxId = sandbox.SandboxId,
                                Name = sandbox.Name,
                                Environment = sandbox.Environment,
                                Status = sandbox.Status,
                                CreatedAt = sandbox.CreatedAt,
                                ExpiresAt = sandbox.ExpiresAt
                            });
                        }
                    }
                }

                return summaries;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list sandboxes");
                return new List<SandboxSummary>();
            }
        }

        public async Task<SandboxAccountResult> CreateSandboxAccountAsync(string sandboxId, SandboxAccountRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Creating sandbox account {AccountId} in {SandboxId}", accountId, sandboxId);

            try
            {
                var account = new SandboxAccount
                {
                    AccountId = accountId,
                    SandboxId = sandboxId,
                    AccountName = request.AccountName,
                    AccountType = request.AccountType,
                    Currency = request.Currency ?? "USD",
                    Balance = request.InitialBalance ?? 10000000m,
                    BIC = request.BIC ?? "TESTUSNYXXX",
                    // PRODUCTION: Random data generation not allowed - requires real service integration
                    _logger.LogError("PRODUCTION: Random data generation not allowed in production");
                    throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");
                    CreatedAt = DateTime.UtcNow
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"sandbox:{sandboxId}:account:{accountId}",
                    JsonSerializer.Serialize(account),
                    TimeSpan.FromDays(30));

                await db.ListRightPushAsync($"sandbox:{sandboxId}:accounts", accountId);

                return new SandboxAccountResult
                {
                    Success = true,
                    AccountId = accountId,
                    Account = account
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create sandbox account {AccountId}", accountId);
                return new SandboxAccountResult
                {
                    Success = false,
                    AccountId = accountId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<SandboxAccount>> GetSandboxAccountsAsync(string sandboxId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting accounts for sandbox {SandboxId}", sandboxId);

            try
            {
                var db = _redis.GetDatabase();
                var accountIds = await db.ListRangeAsync($"sandbox:{sandboxId}:accounts");

                var accounts = new List<SandboxAccount>();
                foreach (var accountId in accountIds)
                {
                    var accountJson = await db.StringGetAsync($"sandbox:{sandboxId}:account:{accountId}");
                    if (accountJson.HasValue)
                    {
                        var account = JsonSerializer.Deserialize<SandboxAccount>(accountJson!);
                        if (account != null)
                        {
                            accounts.Add(account);
                        }
                    }
                }

                return accounts;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get accounts for sandbox {SandboxId}", sandboxId);
                return new List<SandboxAccount>();
            }
        }

        private async Task CreateDefaultSandboxAccountsAsync(string sandboxId, CancellationToken ct)
        {
            var defaultAccounts = new[]
            {
                new SandboxAccountRequest { AccountName = "JPM Sender Account", AccountType = "CHECKING", Currency = "USD", InitialBalance = 100000000m, BIC = "CHABORNYXXX" },
                new SandboxAccountRequest { AccountName = "JPM Receiver Account", AccountType = "CHECKING", Currency = "USD", InitialBalance = 50000000m, BIC = "CHABORNYXXX" },
                new SandboxAccountRequest { AccountName = "Correspondent Bank Account", AccountType = "NOSTRO", Currency = "USD", InitialBalance = 500000000m, BIC = "BABORNYXXX" },
                new SandboxAccountRequest { AccountName = "EUR Settlement Account", AccountType = "CHECKING", Currency = "EUR", InitialBalance = 50000000m, BIC = "CHABORNYXXX" },
                new SandboxAccountRequest { AccountName = "GBP Settlement Account", AccountType = "CHECKING", Currency = "GBP", InitialBalance = 40000000m, BIC = "CHABORNYXXX" }
            };

            foreach (var accountRequest in defaultAccounts)
            {
                await CreateSandboxAccountAsync(sandboxId, accountRequest, ct);
            }
        }
    }
}
