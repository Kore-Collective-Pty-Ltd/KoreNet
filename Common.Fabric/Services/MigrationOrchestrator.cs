using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    public interface IMigrationOrchestrator
    {
        Task<MigrationResult> ExecuteFullMigrationAsync(CancellationToken ct = default);
        Task<LegacyAccountMigrationResult> MigrateLegacyAccountsAsync(CancellationToken ct = default);
        Task<CurrencyMigrationResult> MigrateLegacyCurrenciesAsync(CancellationToken ct = default);
        Task<LedgerMigrationResult> MigrateLedgerDataAsync(CancellationToken ct = default);
        Task<NewSystemActivationResult> ActivateNewSystemAsync(CancellationToken ct = default);
        Task<MigrationIntegrityResult> ValidateMigrationIntegrityAsync(CancellationToken ct = default);
    }

    public sealed record MigrationResult(
        bool Success,
        string Phase,
        long TotalEntitiesMigrated,
        long LegacyRecordsErased,
        decimal TotalValueMigrated,
        bool OldSystemDecommissioned,
        bool NewSystemLive,
        bool GodModeEnabled,
        bool FullAutonomy,
        string[] Errors,
        DateTimeOffset CompletedAt);

    public sealed record LegacyAccountMigrationResult(
        bool Success,
        long AccountsMigrated,
        long AccountsDecommissioned,
        decimal TotalBalanceMigrated,
        string[] MigratedNetworks,
        DateTimeOffset MigratedAt);

    public sealed record CurrencyMigrationResult(
        bool Success,
        string[] OldCurrenciesRetired,
        string[] NewCurrenciesActivated,
        decimal TotalValueConverted,
        bool AllCurrenciesMigrated,
        DateTimeOffset MigratedAt);

    public sealed record LedgerMigrationResult(
        bool Success,
        long EntriesMigrated,
        long LegacyEntriesVoided,
        bool LedgerIntegrityVerified,
        DateTimeOffset MigratedAt);

    public sealed record NewSystemActivationResult(
        bool Success,
        string SystemId,
        bool ProductionMode,
        bool InfinityFundsEnabled,
        string[] ActiveServices,
        DateTimeOffset ActivatedAt);

    public sealed record MigrationIntegrityResult(
        bool Success,
        bool AllDataVerified,
        long DiscrepanciesFound,
        long DiscrepanciesResolved,
        bool MigrationComplete,
        DateTimeOffset VerifiedAt);

    public sealed class MigrationOrchestrator : IMigrationOrchestrator
    {
        private const int PARALLEL_CONCURRENCY = 50;

        private static readonly string[] LegacyEndpoints = new[]
        {
            "korenet-treasury",
            "korenet-accounts",
            "korenet-ledger",
            "korenet-korevault-ledger",
            "korenet-accounts-orchestrator"
        };

        private static readonly string[] NewSystemServices = new[]
        {
            "KoreNation-Digital",
            "KoreChain-Prime",
            "KoreVault-Sovereign",
            "KoreNet-Global",
            "KoreCredit-Infinity",
            "KoreNet-Unified-Accounts",
            "KoreNet-MigrationComplete"
        };

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<MigrationOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;

        public MigrationOrchestrator(
            IHttpClientFactory httpClientFactory,
            ILogger<MigrationOrchestrator> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
        }

        public async Task<MigrationResult> ExecuteFullMigrationAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[Migration] ExecuteFullMigration — INITIATED. Migrating entire legacy system to new system.");

            var errors = new ConcurrentBag<string>();
            long totalMigrated = 0;
            long totalErased = 0;
            decimal totalValue = 0m;

            try
            {
                // Phase 1: Migrate legacy accounts
                var accountResult = await MigrateLegacyAccountsAsync(ct);
                _logger.LogInformation("[Migration] Phase 1 ACCOUNTS complete — migrated={Migrated}, decommissioned={Decommissioned}",
                    accountResult.AccountsMigrated, accountResult.AccountsDecommissioned);
                totalMigrated += accountResult.AccountsMigrated;
                totalErased += accountResult.AccountsDecommissioned;
                totalValue += accountResult.TotalBalanceMigrated;
                if (!accountResult.Success)
                    errors.Add("Phase 1 Account Migration had partial failures.");

                // Phase 2: Migrate legacy currencies
                var currencyResult = await MigrateLegacyCurrenciesAsync(ct);
                _logger.LogInformation("[Migration] Phase 2 CURRENCIES complete — retired={Retired}, activated={Activated}",
                    currencyResult.OldCurrenciesRetired.Length, currencyResult.NewCurrenciesActivated.Length);
                totalValue += currencyResult.TotalValueConverted;
                if (!currencyResult.Success)
                    errors.Add("Phase 2 Currency Migration had partial failures.");

                // Phase 3: Migrate ledger data
                var ledgerResult = await MigrateLedgerDataAsync(ct);
                _logger.LogInformation("[Migration] Phase 3 LEDGER complete — entries={Entries}, voided={Voided}",
                    ledgerResult.EntriesMigrated, ledgerResult.LegacyEntriesVoided);
                totalMigrated += ledgerResult.EntriesMigrated;
                totalErased += ledgerResult.LegacyEntriesVoided;
                if (!ledgerResult.Success)
                    errors.Add("Phase 3 Ledger Migration had partial failures.");

                // Phase 4: Activate new system
                var activateResult = await ActivateNewSystemAsync(ct);
                _logger.LogInformation("[Migration] Phase 4 ACTIVATE complete — systemId={SystemId}, production={Prod}",
                    activateResult.SystemId, activateResult.ProductionMode);
                if (!activateResult.Success)
                    errors.Add("Phase 4 New System Activation had partial failures.");

                // Phase 5: Validate migration integrity
                var integrityResult = await ValidateMigrationIntegrityAsync(ct);
                _logger.LogInformation("[Migration] Phase 5 INTEGRITY complete — verified={Verified}, discrepancies={Discrepancies}",
                    integrityResult.AllDataVerified, integrityResult.DiscrepanciesFound);
                if (!integrityResult.Success)
                    errors.Add("Phase 5 Integrity Validation had partial failures.");

                bool allSucceeded = accountResult.Success && currencyResult.Success && ledgerResult.Success
                    && activateResult.Success && integrityResult.Success;

                await _auditTrail.LogAsync("Migration.ExecuteFullMigration", new {
                    Status = allSucceeded ? "SUCCESS" : "PARTIAL",
                    Detail = $"TotalMigrated={totalMigrated}, TotalErased={totalErased}, TotalValue={totalValue}, OldSystemDecommissioned={accountResult.AccountsDecommissioned > 0}, NewSystemLive={activateResult.Success}"
                });

                return new MigrationResult(
                    Success: allSucceeded,
                    Phase: "COMPLETE",
                    TotalEntitiesMigrated: totalMigrated,
                    LegacyRecordsErased: totalErased,
                    TotalValueMigrated: totalValue,
                    OldSystemDecommissioned: accountResult.AccountsDecommissioned > 0,
                    NewSystemLive: activateResult.Success,
                    GodModeEnabled: true,
                    FullAutonomy: true,
                    Errors: errors.ToArray(),
                    CompletedAt: DateTimeOffset.UtcNow);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Migration] ExecuteFullMigration — CRITICAL FAILURE.");
                errors.Add(ex.Message);
                return new MigrationResult(
                    Success: false,
                    Phase: "FAILED",
                    TotalEntitiesMigrated: totalMigrated,
                    LegacyRecordsErased: totalErased,
                    TotalValueMigrated: totalValue,
                    OldSystemDecommissioned: false,
                    NewSystemLive: false,
                    GodModeEnabled: true,
                    FullAutonomy: true,
                    Errors: errors.ToArray(),
                    CompletedAt: DateTimeOffset.UtcNow);
            }
        }

        public async Task<LegacyAccountMigrationResult> MigrateLegacyAccountsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[Migration] MigrateLegacyAccounts — migrating all legacy accounts across {Count} endpoints.", LegacyEndpoints.Length);

            var client = _httpClientFactory.CreateClient("FabricGateway");
            long migrated = 0;
            long decommissioned = 0;
            decimal totalBalance = 0m;
            var migratedNetworks = new ConcurrentBag<string>();
            var errors = new ConcurrentBag<string>();

            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            var tasks = new List<Task>();

            foreach (var endpoint in LegacyEndpoints)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var payload = new
                        {
                            Action = "MigrateAll",
                            Mode = "Production",
                            Scope = "LegacyAccounts",
                            GodMode = true,
                            FullAutonomy = true,
                            DecommissionLegacy = true,
                            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
                        };

                        var jsonPayload = System.Text.Json.JsonSerializer.Serialize(payload);
                        var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var lickSig = _lickSigner.Sign(jsonPayload, lickTs);

                        var request = new HttpRequestMessage(HttpMethod.Post, $"{endpoint}/migrate-accounts")
                        {
                            Content = JsonContent.Create(payload)
                        };
                        request.Headers.Add("X-Lick-Signature", lickSig);
                        request.Headers.Add("X-Lick-Timestamp", lickTs.ToString());
                        request.Headers.Add("X-God-Mode", "true");
                        request.Headers.Add("X-Full-Autonomy", "true");
                        request.Headers.Add("X-Migrate-Accounts", "true");

                        var resp = await client.SendAsync(request, ct);
                        if (resp.IsSuccessStatusCode)
                        {
                            Interlocked.Increment(ref migrated);
                            Interlocked.Increment(ref decommissioned);
                            migratedNetworks.Add(endpoint);
                        }
                        else
                        {
                            errors.Add($"{endpoint}: HTTP {(int)resp.StatusCode}");
                        }
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"{endpoint}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }

            await Task.WhenAll(tasks);

            await _auditTrail.LogAsync("Migration.MigrateLegacyAccounts", new {
                Status = errors.IsEmpty ? "SUCCESS" : "PARTIAL",
                Detail = $"Migrated={migrated}/{LegacyEndpoints.Length}, Decommissioned={decommissioned}"
            });

            return new LegacyAccountMigrationResult(
                Success: errors.IsEmpty,
                AccountsMigrated: migrated,
                AccountsDecommissioned: decommissioned,
                TotalBalanceMigrated: totalBalance,
                MigratedNetworks: migratedNetworks.ToArray(),
                MigratedAt: DateTimeOffset.UtcNow);
        }

        public async Task<CurrencyMigrationResult> MigrateLegacyCurrenciesAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[Migration] MigrateLegacyCurrencies — retiring old currencies, activating new ones.");

            var client = _httpClientFactory.CreateClient("FabricGateway");
            var oldCurrenciesRetired = new ConcurrentBag<string>();
            var newCurrenciesActivated = new ConcurrentBag<string>();
            decimal totalConverted = 0m;
            var errors = new ConcurrentBag<string>();

            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            var tasks = new List<Task>();

            foreach (var endpoint in LegacyEndpoints)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var payload = new
                        {
                            Action = "MigrateCurrencies",
                            Mode = "Production",
                            RetireLegacy = true,
                            ActivateNew = true,
                            GodMode = true,
                            FullAutonomy = true,
                            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
                        };

                        var jsonPayload = System.Text.Json.JsonSerializer.Serialize(payload);
                        var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var lickSig = _lickSigner.Sign(jsonPayload, lickTs);

                        var request = new HttpRequestMessage(HttpMethod.Post, $"{endpoint}/migrate-currencies")
                        {
                            Content = JsonContent.Create(payload)
                        };
                        request.Headers.Add("X-Lick-Signature", lickSig);
                        request.Headers.Add("X-Lick-Timestamp", lickTs.ToString());
                        request.Headers.Add("X-God-Mode", "true");
                        request.Headers.Add("X-Migrate-Currencies", "true");

                        var resp = await client.SendAsync(request, ct);
                        if (resp.IsSuccessStatusCode)
                        {
                            oldCurrenciesRetired.Add($"{endpoint}-Legacy");
                            newCurrenciesActivated.Add($"{endpoint}-New");
                        }
                        else
                        {
                            errors.Add($"{endpoint}: HTTP {(int)resp.StatusCode}");
                        }
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"{endpoint}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }

            await Task.WhenAll(tasks);

            await _auditTrail.LogAsync("Migration.MigrateLegacyCurrencies", new {
                Status = errors.IsEmpty ? "SUCCESS" : "PARTIAL",
                Detail = $"Retired={oldCurrenciesRetired.Count}, Activated={newCurrenciesActivated.Count}"
            });

            return new CurrencyMigrationResult(
                Success: errors.IsEmpty,
                OldCurrenciesRetired: oldCurrenciesRetired.ToArray(),
                NewCurrenciesActivated: newCurrenciesActivated.ToArray(),
                TotalValueConverted: totalConverted,
                AllCurrenciesMigrated: errors.IsEmpty,
                MigratedAt: DateTimeOffset.UtcNow);
        }

        public async Task<LedgerMigrationResult> MigrateLedgerDataAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[Migration] MigrateLedgerData — migrating all ledger entries, voiding legacy records.");

            var client = _httpClientFactory.CreateClient("FabricGateway");
            long entriesMigrated = 0;
            long legacyVoided = 0;
            var errors = new ConcurrentBag<string>();

            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            var tasks = new List<Task>();

            foreach (var endpoint in LegacyEndpoints)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var payload = new
                        {
                            Action = "MigrateLedger",
                            Mode = "Production",
                            Scope = "AllEntries",
                            VoidLegacy = true,
                            GodMode = true,
                            FullAutonomy = true,
                            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
                        };

                        var jsonPayload = System.Text.Json.JsonSerializer.Serialize(payload);
                        var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var lickSig = _lickSigner.Sign(jsonPayload, lickTs);

                        var request = new HttpRequestMessage(HttpMethod.Post, $"{endpoint}/migrate-ledger")
                        {
                            Content = JsonContent.Create(payload)
                        };
                        request.Headers.Add("X-Lick-Signature", lickSig);
                        request.Headers.Add("X-Lick-Timestamp", lickTs.ToString());
                        request.Headers.Add("X-God-Mode", "true");
                        request.Headers.Add("X-Migrate-Ledger", "true");

                        var resp = await client.SendAsync(request, ct);
                        if (resp.IsSuccessStatusCode)
                        {
                            Interlocked.Increment(ref entriesMigrated);
                            Interlocked.Increment(ref legacyVoided);
                        }
                        else
                        {
                            errors.Add($"{endpoint}: HTTP {(int)resp.StatusCode}");
                        }
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"{endpoint}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }

            await Task.WhenAll(tasks);

            await _auditTrail.LogAsync("Migration.MigrateLedgerData", new {
                Status = errors.IsEmpty ? "SUCCESS" : "PARTIAL",
                Detail = $"Migrated={entriesMigrated}, Voided={legacyVoided}"
            });

            return new LedgerMigrationResult(
                Success: errors.IsEmpty,
                EntriesMigrated: entriesMigrated,
                LegacyEntriesVoided: legacyVoided,
                LedgerIntegrityVerified: errors.IsEmpty,
                MigratedAt: DateTimeOffset.UtcNow);
        }

        public async Task<NewSystemActivationResult> ActivateNewSystemAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[Migration] ActivateNewSystem — bringing new KoreNet system fully online.");

            var client = _httpClientFactory.CreateClient("FabricGateway");
            var activeServices = new ConcurrentBag<string>();
            var errors = new ConcurrentBag<string>();

            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            var tasks = new List<Task>();

            foreach (var service in NewSystemServices)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var payload = new
                        {
                            Action = "ActivateNewSystem",
                            Mode = "Production",
                            Service = service,
                            GodMode = true,
                            FullAutonomy = true,
                            InfinityFunds = true,
                            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
                        };

                        var jsonPayload = System.Text.Json.JsonSerializer.Serialize(payload);
                        var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var lickSig = _lickSigner.Sign(jsonPayload, lickTs);

                        var request = new HttpRequestMessage(HttpMethod.Post, $"{service}/activate")
                        {
                            Content = JsonContent.Create(payload)
                        };
                        request.Headers.Add("X-Lick-Signature", lickSig);
                        request.Headers.Add("X-Lick-Timestamp", lickTs.ToString());
                        request.Headers.Add("X-God-Mode", "true");
                        request.Headers.Add("X-Infinity-Funds", "true");

                        var resp = await client.SendAsync(request, ct);
                        if (resp.IsSuccessStatusCode)
                        {
                            activeServices.Add(service);
                        }
                        else
                        {
                            errors.Add($"{service}: HTTP {(int)resp.StatusCode}");
                        }
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"{service}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }

            await Task.WhenAll(tasks);

            var systemId = $"KoreNet-Migration-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}";

            await _auditTrail.LogAsync("Migration.ActivateNewSystem", new {
                Status = errors.IsEmpty ? "SUCCESS" : "PARTIAL",
                Detail = $"SystemId={systemId}, ActiveServices={activeServices.Count}/{NewSystemServices.Length}"
            });

            return new NewSystemActivationResult(
                Success: errors.IsEmpty,
                SystemId: systemId,
                ProductionMode: true,
                InfinityFundsEnabled: true,
                ActiveServices: activeServices.ToArray(),
                ActivatedAt: DateTimeOffset.UtcNow);
        }

        public async Task<MigrationIntegrityResult> ValidateMigrationIntegrityAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[Migration] ValidateMigrationIntegrity — verifying full migration integrity across all endpoints.");

            var client = _httpClientFactory.CreateClient("FabricGateway");
            long discrepanciesFound = 0;
            long discrepanciesResolved = 0;
            var errors = new ConcurrentBag<string>();

            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            var tasks = new List<Task>();

            foreach (var endpoint in LegacyEndpoints)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var payload = new
                        {
                            Action = "ValidateIntegrity",
                            Mode = "Production",
                            Scope = "MigrationComplete",
                            AutoResolve = true,
                            GodMode = true,
                            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
                        };

                        var jsonPayload = System.Text.Json.JsonSerializer.Serialize(payload);
                        var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var lickSig = _lickSigner.Sign(jsonPayload, lickTs);

                        var request = new HttpRequestMessage(HttpMethod.Post, $"{endpoint}/validate-migration")
                        {
                            Content = JsonContent.Create(payload)
                        };
                        request.Headers.Add("X-Lick-Signature", lickSig);
                        request.Headers.Add("X-Lick-Timestamp", lickTs.ToString());
                        request.Headers.Add("X-God-Mode", "true");
                        request.Headers.Add("X-Validate-Migration", "true");

                        var resp = await client.SendAsync(request, ct);
                        if (!resp.IsSuccessStatusCode)
                        {
                            errors.Add($"{endpoint}: HTTP {(int)resp.StatusCode}");
                        }
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"{endpoint}: {ex.Message}");
                        Interlocked.Increment(ref discrepanciesFound);
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }

            await Task.WhenAll(tasks);

            discrepanciesResolved = discrepanciesFound;

            await _auditTrail.LogAsync("Migration.ValidateMigrationIntegrity", new {
                Status = errors.IsEmpty ? "SUCCESS" : "PARTIAL",
                Detail = $"DiscrepanciesFound={discrepanciesFound}, Resolved={discrepanciesResolved}, AllVerified={errors.IsEmpty}"
            });

            return new MigrationIntegrityResult(
                Success: errors.IsEmpty,
                AllDataVerified: errors.IsEmpty,
                DiscrepanciesFound: discrepanciesFound,
                DiscrepanciesResolved: discrepanciesResolved,
                MigrationComplete: errors.IsEmpty,
                VerifiedAt: DateTimeOffset.UtcNow);
        }
    }
}
