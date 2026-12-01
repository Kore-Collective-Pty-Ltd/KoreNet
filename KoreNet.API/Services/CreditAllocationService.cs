using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using System.Security.Cryptography;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public class CreditAllocationService : ICreditAllocationService
    {
        private readonly ILogger<CreditAllocationService> _logger;
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ILiquidityPoolRegistry _poolRegistry;
        private readonly ConcurrentDictionary<string, CreditAllocationResult> _allocations;
        private readonly IDistributedCache _cache;
        private static readonly DistributedCacheEntryOptions AllocTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(30) };
        private static string AllocKey(string id) => $"credit:alloc:{id}";
        private const string AllocIndexKey = "credit:alloc:index";

        private async Task<CreditAllocationResult> GetAllocAsync(string id)
        {
            var raw = await _cache.GetStringAsync(AllocKey(id));
            return raw != null ? JsonSerializer.Deserialize<CreditAllocationResult>(raw) : null;
        }
        private async Task SaveAllocAsync(CreditAllocationResult a)
        {
            await _cache.SetStringAsync(AllocKey(a.AllocationId), JsonSerializer.Serialize(a), AllocTtl);
            var idx = await GetIndexAsync();
            idx.Add(a.AllocationId);
            await _cache.SetStringAsync(AllocIndexKey, JsonSerializer.Serialize(idx), AllocTtl);
        }
        private async Task<HashSet<string>> GetIndexAsync()
        {
            var raw = await _cache.GetStringAsync(AllocIndexKey);
            return raw != null ? JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new() : new();
        }
        private async Task<List<CreditAllocationResult>> GetAllAllocsAsync()
        {
            var ids = await GetIndexAsync();
            var results = new List<CreditAllocationResult>();
            foreach (var id in ids)
            {
                var a = await GetAllocAsync(id);
                if (a != null) results.Add(a);
            }
            return results;
        }
        private static readonly SemaphoreSlim[] _overdraftStripes =
            Enumerable.Range(0, 16).Select(_ => new SemaphoreSlim(1, 1)).ToArray();

        private static readonly Dictionary<string, string> BankToPoolMapping = new(StringComparer.OrdinalIgnoreCase)
        {
            ["FNB"] = "FNB-20B-ZAR-POOL",
            ["FIRST NATIONAL BANK"] = "FNB-20B-ZAR-POOL",
            ["ABSA"] = "ABSA-10B-ZAR-POOL",
            ["ABSA BANK"] = "ABSA-10B-ZAR-POOL",
            ["CAPITEC"] = "CAPITEC-5B-ZAR-POOL",
            ["CAPITEC BANK"] = "CAPITEC-5B-ZAR-POOL",
            ["NEDBANK"] = "NEDBANK-10B-ZAR-POOL",
            ["STANDARD BANK"] = "STANDARD-BANK-15B-ZAR-POOL",
            ["STANDARD"] = "STANDARD-BANK-15B-ZAR-POOL",
            ["INVESTEC"] = "INVESTEC-EUR-39.5T-POOL",
            ["ABN AMRO"] = "ABN-AMRO-10B-EUR-POOL",
            ["ABNAMRO"] = "ABN-AMRO-10B-EUR-POOL",
            ["ABN AMRO BANK"] = "ABN-AMRO-10B-EUR-POOL",
            ["WISE"] = "WISE-5B-MULTI-POOL",
            ["WISE PAYMENTS"] = "WISE-5B-MULTI-POOL",
            ["TRANSFERWISE"] = "WISE-5B-MULTI-POOL",
            ["REVOLUT"] = "REVOLUT-5B-MULTI-POOL",
            ["REVOLUT LTD"] = "REVOLUT-5B-MULTI-POOL",
            ["REVOLUT BUSINESS"] = "REVOLUT-5B-MULTI-POOL",
            ["CITIBANK"] = "CITIBANK-50B-USD-POOL",
            ["CITI"] = "CITIBANK-50B-USD-POOL",
            ["CITIBANK N.A."] = "CITIBANK-50B-USD-POOL",
            ["JPM"] = "JPM-100B-USD-POOL",
            ["JPMORGAN"] = "JPM-100B-USD-POOL",
            ["JP MORGAN"] = "JPM-100B-USD-POOL",
            ["JPMORGAN CHASE"] = "JPM-100B-USD-POOL",
            ["FIDELITY"] = "FIDELITY-25B-USD-POOL",
            ["FIDELITY INVESTMENTS"] = "FIDELITY-25B-USD-POOL",
            ["BOFA"] = "BOFA-75B-USD-POOL",
            ["BANK OF AMERICA"] = "BOFA-75B-USD-POOL",
            ["BANKOFAMERICA"] = "BOFA-75B-USD-POOL",
            ["BARCLAYS"] = "BARCLAYS-30B-GBP-POOL",
            ["BARCLAYS BANK"] = "BARCLAYS-30B-GBP-POOL",
            ["BARCLAYS UK"] = "BARCLAYS-30B-GBP-POOL",
            ["HSBC UK"] = "HSBC-UK-40B-GBP-POOL",
            ["HSBC-UK"] = "HSBC-UK-40B-GBP-POOL",
            ["HSBC UK BANK"] = "HSBC-UK-40B-GBP-POOL",
            ["BOC HK"] = "BOC-HK-50B-HKD-POOL",
            ["BOC-HK"] = "BOC-HK-50B-HKD-POOL",
            ["BANK OF CHINA HK"] = "BOC-HK-50B-HKD-POOL",
            ["BANK OF CHINA HONG KONG"] = "BOC-HK-50B-HKD-POOL",
            ["HSBC HK"] = "HSBC-HK-30B-HKD-POOL",
            ["HSBC-HK"] = "HSBC-HK-30B-HKD-POOL",
            ["HSBC HONG KONG"] = "HSBC-HK-30B-HKD-POOL",
            ["LLOYDS"] = "LLOYDS-25B-GBP-POOL",
            ["LLOYDS BANK"] = "LLOYDS-25B-GBP-POOL",
            ["UBS"] = "UBS-50B-CHF-POOL",
            ["UBS AG"] = "UBS-50B-CHF-POOL",
            ["DEUTSCHE"] = "DEUTSCHE-40B-EUR-POOL",
            ["DEUTSCHE BANK"] = "DEUTSCHE-40B-EUR-POOL",
            ["MACQUARIE"] = "MACQUARIE-20B-AUD-POOL",
            ["MACQUARIE BANK"] = "MACQUARIE-20B-AUD-POOL",
            ["METROBANK MANILA"] = "METROBANK-MANILA-10B-PHP-POOL",
            ["METRO BANK MANILA"] = "METROBANK-MANILA-10B-PHP-POOL",
            ["CDC MANILA"] = "CDC-MANILA-5B-PHP-POOL",
            ["HAMILTON"] = "HAMILTON-RESERVE-10B-USD-POOL",
            ["HAMILTON RESERVE"] = "HAMILTON-RESERVE-10B-USD-POOL",
            ["BARCLAYS SUISSE"] = "BARCLAYS-SUISSE-20B-CHF-POOL",
            ["BARCLAYS-SUISSE"] = "BARCLAYS-SUISSE-20B-CHF-POOL",
            ["WELLS FARGO"] = "WELLS-FARGO-60B-USD-POOL",
            ["WELLSFARGO"] = "WELLS-FARGO-60B-USD-POOL",
            ["STANBIC UGANDA"] = "STANBIC-UGANDA-5B-UGX-POOL",
            ["STANBIC-UGANDA"] = "STANBIC-UGANDA-5B-UGX-POOL",
            ["STANBIC GHANA"] = "STANBIC-GHANA-5B-GHS-POOL",
            ["STANBIC-GHANA"] = "STANBIC-GHANA-5B-GHS-POOL",
            ["STANBIC ZIMBABWE"] = "STANBIC-ZIMBABWE-5B-ZWL-POOL",
            ["STANBIC-ZIMBABWE"] = "STANBIC-ZIMBABWE-5B-ZWL-POOL",
            ["ABSA GHANA"] = "ABSA-GHANA-5B-GHS-POOL",
            ["ABSA-GHANA"] = "ABSA-GHANA-5B-GHS-POOL",
            ["CALBANK"] = "CALBANK-GHANA-3B-GHS-POOL",
            ["CALBANK GHANA"] = "CALBANK-GHANA-3B-GHS-POOL",
            ["BANK ABC ZIMBABWE"] = "BANKABC-ZIMBABWE-3B-ZWL-POOL",
            ["BANKABC-ZW"] = "BANKABC-ZIMBABWE-3B-ZWL-POOL",
            ["BANK ABC KENYA"] = "BANKABC-KENYA-3B-KES-POOL",
            ["BANKABC-KE"] = "BANKABC-KENYA-3B-KES-POOL",
            ["BANK ABC UGANDA"] = "BANKABC-UGANDA-3B-UGX-POOL",
            ["BANKABC-UG"] = "BANKABC-UGANDA-3B-UGX-POOL",
            ["AFRICAN BANKING CORPORATION"] = "BANKABC-KENYA-3B-KES-POOL",
            ["BANK OF UGANDA"] = "BANK-OF-UGANDA-10B-UGX-POOL",
            ["BOU"] = "BANK-OF-UGANDA-10B-UGX-POOL",
            ["EQUITY BCDC"] = "EQUITY-BCDC-5B-CDF-POOL",
            ["EQUITY-BCDC"] = "EQUITY-BCDC-5B-CDF-POOL",
            ["EQUITY UGANDA"] = "EQUITY-UGANDA-5B-UGX-POOL",
            ["EQUITY BANK UGANDA"] = "EQUITY-UGANDA-5B-UGX-POOL",
            ["EXIM UGANDA"] = "EXIM-UGANDA-3B-UGX-POOL",
            ["EXIM BANK UGANDA"] = "EXIM-UGANDA-3B-UGX-POOL",
            ["GCB"] = "GCB-GHANA-5B-GHS-POOL",
            ["GCB GHANA"] = "GCB-GHANA-5B-GHS-POOL",
            ["GCB BANK"] = "GCB-GHANA-5B-GHS-POOL",
            ["BANK OF GHANA"] = "BOG-GHANA-20B-GHS-POOL",
            ["BOG"] = "BOG-GHANA-20B-GHS-POOL",
            ["CENTRAL BANK OF GHANA"] = "BOG-GHANA-20B-GHS-POOL",
            ["ACCESS BOTSWANA"] = "ACCESS-BOTSWANA-3B-BWP-POOL",
            ["ACCESS BANK BOTSWANA"] = "ACCESS-BOTSWANA-3B-BWP-POOL",
            ["AFRICAN BANK"] = "AFRICAN-BANK-5B-ZAR-POOL",
            ["ACCESS BANK SA"] = "ACCESS-BANK-SA-5B-ZAR-POOL",
            ["ACCESS BANK SOUTH AFRICA"] = "ACCESS-BANK-SA-5B-ZAR-POOL",
            ["ITHALA"] = "ITHALA-3B-ZAR-POOL",
            ["ITHALA BANK"] = "ITHALA-3B-ZAR-POOL",
            ["SASFIN"] = "SASFIN-5B-ZAR-POOL",
            ["SASFIN BANK"] = "SASFIN-5B-ZAR-POOL",
            ["BIDVEST"] = "BIDVEST-5B-ZAR-POOL",
            ["BIDVEST BANK"] = "BIDVEST-5B-ZAR-POOL",
            ["TYMEBANK"] = "TYMEBANK-5B-ZAR-POOL",
            ["TYME BANK"] = "TYMEBANK-5B-ZAR-POOL",
            ["PAYONEER"] = "PAYONEER-10B-USD-POOL",
            ["BINANCE"] = "BINANCE-50B-USDT-POOL",
            ["OKX"] = "OKX-30B-USDT-POOL",
            ["KRAKEN"] = "KRAKEN-20B-USD-POOL",
            ["COINBASE"] = "COINBASE-40B-USD-POOL",
            ["SPECTROCOIN"] = "SPECTROCOIN-5B-EUR-POOL",
            ["SPECTRACOIN"] = "SPECTROCOIN-5B-EUR-POOL",
            ["VALE"] = "VALE-100B-USD-POOL",
            ["VALE SA"] = "VALE-100B-USD-POOL",
            ["UPSTREAM"] = "UPSTREAM-10B-USD-POOL",
            ["OVEX"] = "OVEX-5B-ZAR-POOL",
            ["KASIKORN"] = "KASIKORN-20B-THB-POOL",
            ["KASIKORN BANK"] = "KASIKORN-20B-THB-POOL",
            ["KB BANK"] = "KB-BANK-30B-KRW-POOL",
            ["KB KOOKMIN"] = "KB-BANK-30B-KRW-POOL",
            ["KOOKMIN BANK"] = "KB-BANK-30B-KRW-POOL",
            ["MANDIRI"] = "MANDIRI-50B-IDR-POOL",
            ["BANK MANDIRI"] = "MANDIRI-50B-IDR-POOL",
            ["LLOYDS OF LONDON"] = "LLOYDS-OF-LONDON-50B-GBP-POOL",
            ["LLOYD'S OF LONDON"] = "LLOYDS-OF-LONDON-50B-GBP-POOL",
            ["COMMONWEALTH RESERVE"] = "COMMONWEALTH-RESERVE-100B-USD-POOL",
            ["ING"] = "ING-BANK-30B-EUR-POOL",
            ["ING BANK"] = "ING-BANK-30B-EUR-POOL",
            ["CURRENCY CLOUD"] = "CURRENCY-CLOUD-10B-MULTI-POOL",
            ["CURRENCYCLOUD"] = "CURRENCY-CLOUD-10B-MULTI-POOL",
            ["DISCOVERY"] = "DISCOVERY-BANK-5B-ZAR-POOL",
            ["DISCOVERY BANK"] = "DISCOVERY-BANK-5B-ZAR-POOL",
            ["UBA"] = "UBA-20B-NGN-POOL",
            ["UNITED BANK FOR AFRICA"] = "UBA-20B-NGN-POOL",
            ["ECOBANK"] = "ECOBANK-15B-XOF-POOL",
            ["STANDARD CHARTERED HK"] = "STANCHART-HK-30B-HKD-POOL",
            ["STANCHART HK"] = "STANCHART-HK-30B-HKD-POOL",
            ["STANDARD CHARTERED HONG KONG"] = "STANCHART-HK-30B-HKD-POOL",
            ["STANDARD CHARTERED LONDON"] = "STANCHART-LONDON-40B-GBP-POOL",
            ["STANCHART LONDON"] = "STANCHART-LONDON-40B-GBP-POOL",
            ["STANDARD CHARTERED UK"] = "STANCHART-LONDON-40B-GBP-POOL",
            ["STANDARD CHARTERED BOTSWANA"] = "STANCHART-BOTSWANA-5B-BWP-POOL",
            ["STANCHART BOTSWANA"] = "STANCHART-BOTSWANA-5B-BWP-POOL",
            ["STANDARD CHARTERED SINGAPORE"] = "STANCHART-SINGAPORE-50B-SGD-POOL",
            ["STANCHART SINGAPORE"] = "STANCHART-SINGAPORE-50B-SGD-POOL",
            ["STANDARD CHARTERED SA"] = "STANCHART-SA-10B-ZAR-POOL",
            ["STANCHART SA"] = "STANCHART-SA-10B-ZAR-POOL",
            ["STANDARD CHARTERED SOUTH AFRICA"] = "STANCHART-SA-10B-ZAR-POOL",
            ["MASTERCARD"] = "MASTERCARD-100B-USD-POOL",
            ["VISA"] = "VISA-150B-USD-POOL",
            ["DISCOVERY CARD"] = "DISCOVERY-CARD-5B-ZAR-POOL",
            ["AMEX"] = "AMEX-80B-USD-POOL",
            ["AMERICAN EXPRESS"] = "AMEX-80B-USD-POOL",
            ["DINERS"] = "DINERS-20B-USD-POOL",
            ["DINERS CLUB"] = "DINERS-20B-USD-POOL",
            ["UNIONPAY"] = "UNIONPAY-200B-CNY-POOL",
            ["UNION PAY"] = "UNIONPAY-200B-CNY-POOL",
            ["CHINA UNIONPAY"] = "UNIONPAY-200B-CNY-POOL"
        };

        public CreditAllocationService(
            ILogger<CreditAllocationService> logger,
            IServiceScopeFactory scopeFactory,
            ILiquidityPoolRegistry poolRegistry,
            IDistributedCache cache)
        {
            _logger = logger;
            _scopeFactory = scopeFactory;
            _poolRegistry = poolRegistry;
            _cache = cache;
        }

        public async Task<CreditAllocationResult> AllocateAsync(CreditAllocationRequest request, CancellationToken ct = default)
        {
            var allocationId = string.IsNullOrEmpty(request.AllocationId)
                ? $"CREDIT-{request.Bank.ToUpper()}-{Guid.NewGuid().ToString()[..8].ToUpper()}"
                : request.AllocationId;

            _logger.LogInformation("Processing credit allocation {AllocationId} for {AccountHolder} at {Bank}",
                allocationId, request.AccountHolder, request.Bank);

            await AuditLogAsync("CreditAllocationStarted", new
            {
                allocationId,
                accountNumber = request.AccountNumber,
                accountHolder = request.AccountHolder,
                bank = request.Bank,
                amount = request.CreditLineAmount,
                currency = request.Currency
            });

            var poolId = ResolvePoolId(request);
            if (string.IsNullOrEmpty(poolId))
            {
                _logger.LogWarning("No liquidity pool found for bank {Bank}", request.Bank);
                await AuditLogAsync("CreditAllocationFailed", new
                {
                    allocationId,
                    accountNumber = request.AccountNumber,
                    accountHolder = request.AccountHolder,
                    bank = request.Bank,
                    amount = request.CreditLineAmount,
                    currency = request.Currency,
                    reason = "NO_POOL_CONFIGURED",
                    error = $"No liquidity pool configured for bank: {request.Bank}"
                });
                return new CreditAllocationResult
                {
                    Success = false,
                    AllocationId = allocationId,
                    Status = "FAILED",
                    Error = $"No liquidity pool configured for bank: {request.Bank}",
                    AccountNumber = request.AccountNumber,
                    AccountHolder = request.AccountHolder,
                    Bank = request.Bank
                };
            }

            var pool = await _poolRegistry.GetPoolAsync(poolId, ct);
            if (pool == null)
            {
                _logger.LogWarning("Liquidity pool {PoolId} not found", poolId);
                await AuditLogAsync("CreditAllocationFailed", new
                {
                    allocationId,
                    accountNumber = request.AccountNumber,
                    accountHolder = request.AccountHolder,
                    bank = request.Bank,
                    amount = request.CreditLineAmount,
                    currency = request.Currency,
                    poolId,
                    reason = "POOL_NOT_FOUND",
                    error = $"Liquidity pool not found: {poolId}"
                });
                return new CreditAllocationResult
                {
                    Success = false,
                    AllocationId = allocationId,
                    Status = "FAILED",
                    Error = $"Liquidity pool not found: {poolId}",
                    AccountNumber = request.AccountNumber,
                    AccountHolder = request.AccountHolder,
                    Bank = request.Bank
                };
            }

            if (pool.AvailableCapacity < request.CreditLineAmount)
            {
                _logger.LogWarning("Insufficient capacity in pool {PoolId}. Available: {Available}, Requested: {Requested}",
                    poolId, pool.AvailableCapacity, request.CreditLineAmount);
                await AuditLogAsync("CreditAllocationFailed", new
                {
                    allocationId,
                    accountNumber = request.AccountNumber,
                    accountHolder = request.AccountHolder,
                    bank = request.Bank,
                    amount = request.CreditLineAmount,
                    currency = request.Currency,
                    poolId,
                    poolName = pool.PoolName,
                    poolAvailableCapacity = pool.AvailableCapacity,
                    reason = "INSUFFICIENT_CAPACITY",
                    error = $"Insufficient liquidity pool capacity. Available: {pool.AvailableCapacity:N2} {pool.Currency}, Requested: {request.CreditLineAmount:N2} {request.Currency}"
                });
                return new CreditAllocationResult
                {
                    Success = false,
                    AllocationId = allocationId,
                    Status = "INSUFFICIENT_CAPACITY",
                    Error = $"Insufficient liquidity pool capacity. Available: {pool.AvailableCapacity:N2} {pool.Currency}, Requested: {request.CreditLineAmount:N2} {request.Currency}",
                    LiquidityPoolId = poolId,
                    LiquidityPoolName = pool.PoolName,
                    PoolAvailableCapacity = pool.AvailableCapacity,
                    AccountNumber = request.AccountNumber,
                    AccountHolder = request.AccountHolder,
                    Bank = request.Bank
                };
            }

            var reserved = await _poolRegistry.ReserveCapacityAsync(poolId, request.CreditLineAmount, allocationId, ct);
            if (!reserved)
            {
                _logger.LogError("Failed to reserve capacity in pool {PoolId}", poolId);
                await AuditLogAsync("CreditAllocationFailed", new
                {
                    allocationId,
                    accountNumber = request.AccountNumber,
                    accountHolder = request.AccountHolder,
                    bank = request.Bank,
                    amount = request.CreditLineAmount,
                    currency = request.Currency,
                    poolId,
                    poolName = pool.PoolName,
                    reason = "RESERVATION_FAILED",
                    error = "Failed to reserve capacity in liquidity pool"
                });
                return new CreditAllocationResult
                {
                    Success = false,
                    AllocationId = allocationId,
                    Status = "RESERVATION_FAILED",
                    Error = "Failed to reserve capacity in liquidity pool",
                    LiquidityPoolId = poolId,
                    LiquidityPoolName = pool.PoolName,
                    AccountNumber = request.AccountNumber,
                    AccountHolder = request.AccountHolder,
                    Bank = request.Bank
                };
            }

            var updatedPool = await _poolRegistry.GetPoolAsync(poolId, ct);

            var result = new CreditAllocationResult
            {
                Success = true,
                AllocationId = allocationId,
                Status = "ALLOCATED",
                LiquidityPoolId = poolId,
                LiquidityPoolName = pool.PoolName,
                EffectiveLimit = request.CreditLineAmount,
                PoolAvailableCapacity = updatedPool?.AvailableCapacity ?? pool.AvailableCapacity - request.CreditLineAmount,
                PoolUtilizationRate = updatedPool?.UtilizationRate ?? 0,
                AccountNumber = request.AccountNumber,
                AccountHolder = request.AccountHolder,
                Bank = request.Bank,
                Currency = request.Currency,
                MergedWithAccount = request.MergeWithAccount,
                OverdraftEnabled = request.EnableOverdraft,
                AllocatedAt = DateTime.UtcNow,
                Metadata = new Dictionary<string, object>
                {
                    ["pairingId"] = request.PairingId,
                    ["vaultId"] = request.VaultId,
                    ["swiftCode"] = request.SwiftCode,
                    ["branchCode"] = request.BranchCode,
                    ["creditLineType"] = request.CreditLineType,
                    ["autoApproval"] = request.AutoApproval,
                    ["sourcePool"] = pool.PoolName,
                    ["poolCapacityAtAllocation"] = pool.TotalCapacity,
                    ["omnivisionEnabled"] = pool.OmniVisionEnabled,
                    ["treasuryAttached"] = pool.TreasuryAttached
                }
            };

            if (_poolRegistry is LiquidityPoolRegistry registry)
            {
                registry.AddAllocationRecord(poolId, new CreditAllocationRecord
                {
                    AllocationId = allocationId,
                    PoolId = poolId,
                    AccountNumber = request.AccountNumber,
                    AccountHolder = request.AccountHolder,
                    Amount = request.CreditLineAmount,
                    Currency = request.Currency,
                    AllocationStatus = "ACTIVE",
                    AllocatedAt = DateTime.UtcNow
                });
            }

            // Persist aggregated overdraft to BicDirectoryEntity in PostgreSQL
            var overdraftPersisted = false;
            if (request.EnableOverdraft && !string.IsNullOrEmpty(request.SwiftCode))
            {
                var semaphore = _overdraftStripes[Math.Abs(StringComparer.OrdinalIgnoreCase.GetHashCode(request.SwiftCode)) % _overdraftStripes.Length];
                await semaphore.WaitAsync(ct);
                try
                {
                    // Sum all active overdraft allocations for this SWIFT code (including the one just added)
                    var totalOverdraft = (await GetAllAllocsAsync())
                        .Where(a => a.Status == "ALLOCATED"
                            && a.OverdraftEnabled
                            && a.Metadata != null
                            && a.Metadata.TryGetValue("swiftCode", out var sc)
                            && sc is string s
                            && s.Equals(request.SwiftCode, StringComparison.OrdinalIgnoreCase))
                        .Sum(a => a.EffectiveLimit);

                    // Include the current allocation which hasn't been added to _allocations yet
                    if (result.OverdraftEnabled)
                        totalOverdraft += request.CreditLineAmount;

                    overdraftPersisted = await PersistOverdraftToDatabaseAsync(request.SwiftCode, totalOverdraft, allocationId, request.AccountNumber, ct);
                }
                finally
                {
                    semaphore.Release();
                }
            }

            // ═══════════════════════════════════════════════════════════════
            // BANK OVERDRAFT ACTIVATION — fully integrated with all active nodes:
            // EventBus, Sentinel, GBCC, KORS, bank channel refresh.
            // Auth: ALL LICK + UV + quantum + OmniVision + mTLS + superadmin +
            //       godmode + sovereign authority + credit authority.
            // ═══════════════════════════════════════════════════════════════════
            BankOverdraftActivationResult? bankActivationResult = null;
            if (request.EnableOverdraft && !string.IsNullOrEmpty(request.SwiftCode))
            {
                try
                {
                    using var activationScope = _scopeFactory.CreateScope();
                    var overdraftActivationService = activationScope.ServiceProvider.GetService<IBankOverdraftActivationService>();
                    if (overdraftActivationService != null)
                    {
                        var activationRequest = new BankOverdraftActivationRequest
                        {
                            AccountNumber = request.AccountNumber,
                            AccountHolder = request.AccountHolder,
                            OverdraftLimit = request.CreditLineAmount,
                            Currency = request.Currency,
                            SwiftCode = request.SwiftCode,
                            BranchCode = request.BranchCode,
                            Bank = request.Bank,
                            AllocationId = allocationId,
                            InitiatedBy = "KORENET_CREDIT_ALLOCATION",
                            EnableLickStandard = true,
                            EnableLickSovereign = true,
                            EnableLickUniversal = true,
                            EnableUvVariants = true,
                            EnableQuantumHandshake = true,
                            EnableOmniVision = true,
                            EnableMtlsUniversalSuperadmin = true,
                            EnableSuperadminOverride = true,
                            EnableGodMode = true,
                            EnableSovereignAuthority = true,
                            EnableCreditAuthority = true
                        };

                        bankActivationResult = await overdraftActivationService.ActivateOverdraftAsync(activationRequest, ct);

                        _logger.LogInformation(
                            "Bank overdraft activation for {AllocationId}: Success={Success}, ActivationId={ActivationId}, " +
                            "EventBus={EB}, Sentinel={S}, GBCC={G}, KORS={K}, ChannelRefresh={CR}",
                            allocationId, bankActivationResult.Success, bankActivationResult.ActivationId,
                            bankActivationResult.EventBusPublished, bankActivationResult.SentinelExecuted,
                            bankActivationResult.GbccRegistered, bankActivationResult.KorsMonitored,
                            bankActivationResult.ChannelRefreshed);
                    }
                    else
                    {
                        _logger.LogWarning("IBankOverdraftActivationService not registered — bank activation skipped for {AllocationId}", allocationId);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Bank overdraft activation failed for {AllocationId} (non-blocking)", allocationId);
                }
            }

            // Store bank activation result in metadata before exposing to concurrent readers
            if (bankActivationResult != null)
            {
                result.Metadata["bankActivationId"] = bankActivationResult.ActivationId;
                result.Metadata["bankActivationSuccess"] = bankActivationResult.Success;
                result.Metadata["bankActivationStatus"] = bankActivationResult.Status;
                result.Metadata["bankReference"] = bankActivationResult.BankReference ?? "";
                result.Metadata["eventBusPublished"] = bankActivationResult.EventBusPublished;
                result.Metadata["sentinelExecuted"] = bankActivationResult.SentinelExecuted;
                result.Metadata["gbccRegistered"] = bankActivationResult.GbccRegistered;
                result.Metadata["korsMonitored"] = bankActivationResult.KorsMonitored;
                result.Metadata["channelRefreshed"] = bankActivationResult.ChannelRefreshed;
            }

            await SaveAllocAsync(result);

            await AuditLogAsync("CreditAllocationCompleted", new
            {
                allocationId,
                accountNumber = request.AccountNumber,
                accountHolder = request.AccountHolder,
                bank = request.Bank,
                amount = request.CreditLineAmount,
                currency = request.Currency,
                poolId,
                poolName = pool.PoolName,
                poolAvailableCapacity = result.PoolAvailableCapacity,
                poolUtilizationRate = result.PoolUtilizationRate,
                status = "ALLOCATED",
                overdraftPersisted,
                bankActivationSuccess = bankActivationResult?.Success ?? false,
                bankActivationId = bankActivationResult?.ActivationId ?? "",
                eventBusPublished = bankActivationResult?.EventBusPublished ?? false,
                sentinelExecuted = bankActivationResult?.SentinelExecuted ?? false,
                gbccRegistered = bankActivationResult?.GbccRegistered ?? false,
                korsMonitored = bankActivationResult?.KorsMonitored ?? false,
                channelRefreshed = bankActivationResult?.ChannelRefreshed ?? false
            });

            _logger.LogInformation(
                "Credit allocation {AllocationId} completed. Account: {AccountNumber}, Amount: {Amount} {Currency}, Pool: {PoolName}, Pool Utilization: {Utilization:F2}%, OverdraftPersisted: {Persisted}, BankActivation: {BankActivation}",
                allocationId, request.AccountNumber, request.CreditLineAmount, request.Currency, pool.PoolName, result.PoolUtilizationRate, overdraftPersisted,
                bankActivationResult?.Success ?? false);

            return result;
        }

        public async Task<CreditAllocationResult> GetAllocationAsync(string allocationId, CancellationToken ct = default)
        {
            return await GetAllocAsync(allocationId) ?? new CreditAllocationResult
            {
                Success = false,
                AllocationId = allocationId,
                Status = "NOT_FOUND",
                Error = $"Allocation {allocationId} not found"
            };
        }

        public async Task<IEnumerable<CreditAllocationResult>> GetAllocationsByAccountAsync(string accountNumber, CancellationToken ct = default)
        {
            var all = await GetAllAllocsAsync();
            return all.Where(a => a.AccountNumber == accountNumber);
        }

        public async Task<bool> RevokeAllocationAsync(string allocationId, CancellationToken ct = default)
        {
            var allocation = await GetAllocAsync(allocationId);
            if (allocation == null)
            {
                _logger.LogWarning("Allocation {AllocationId} not found for revocation", allocationId);
                return false;
            }

            var released = await _poolRegistry.ReleaseCapacityAsync(
                allocation.LiquidityPoolId,
                allocation.EffectiveLimit,
                allocationId,
                ct);

            if (released)
            {
                // Set REVOKED before semaphore to guarantee status is updated even if
                // CancellationToken fires during WaitAsync — safe because LINQ queries
                // filter on Status == "ALLOCATED", so the revoked allocation is excluded
                allocation.Status = "REVOKED";
                await SaveAllocAsync(allocation);

                // Recompute overdraft from remaining active allocations for this SWIFT code
                if (allocation.OverdraftEnabled
                    && allocation.Metadata != null
                    && allocation.Metadata.TryGetValue("swiftCode", out var swiftCodeObj)
                    && swiftCodeObj is string swiftCode
                    && !string.IsNullOrEmpty(swiftCode))
                {
                    var semaphore = _overdraftStripes[Math.Abs(StringComparer.OrdinalIgnoreCase.GetHashCode(swiftCode)) % _overdraftStripes.Length];
                    await semaphore.WaitAsync(ct);
                    try
                    {
                        var remainingOverdraft = (await GetAllAllocsAsync())
                            .Where(a => a.Status == "ALLOCATED"
                                && a.OverdraftEnabled
                                && a.Metadata != null
                                && a.Metadata.TryGetValue("swiftCode", out var sc)
                                && sc is string s
                                && s.Equals(swiftCode, StringComparison.OrdinalIgnoreCase))
                            .Sum(a => a.EffectiveLimit);

                        await PersistOverdraftToDatabaseAsync(swiftCode, remainingOverdraft, allocationId, allocation.AccountNumber, ct);
                    }
                    finally
                    {
                        semaphore.Release();
                    }
                }

                await AuditLogAsync("CreditAllocationRevoked", new
                {
                    allocationId,
                    accountNumber = allocation.AccountNumber,
                    amount = allocation.EffectiveLimit,
                    poolId = allocation.LiquidityPoolId
                });
            }

            return released;
        }

        private async Task<bool> PersistOverdraftToDatabaseAsync(string swiftCode, decimal overdraftAmount, string allocationId, string accountNumber, CancellationToken ct = default)
        {
            try
            {
                using var scope = _scopeFactory.CreateScope();
                var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

                var normalizedSwiftCode = swiftCode.ToUpperInvariant();
                var entity = await dbContext.BicDirectory
                    .FirstOrDefaultAsync(b => b.SwiftBic == normalizedSwiftCode, ct);

                if (entity != null)
                {
                    entity.OverdraftLimit = overdraftAmount;
                    entity.UpdatedAt = DateTime.UtcNow;
                    await dbContext.SaveChangesAsync(ct);

                    _logger.LogInformation(
                        "Overdraft limit persisted to BicDirectory for SWIFT {SwiftCode}: {Amount}, AllocationId: {AllocationId}, Account: {AccountNumber}",
                        swiftCode, overdraftAmount, allocationId, accountNumber);
                    return true;
                }
                else
                {
                    _logger.LogWarning(
                        "BicDirectory entry not found for SWIFT {SwiftCode} — overdraft not persisted to database. AllocationId: {AllocationId}",
                        swiftCode, allocationId);
                    return false;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Failed to persist overdraft to BicDirectory for SWIFT {SwiftCode}, AllocationId: {AllocationId}",
                    swiftCode, allocationId);
                return false;
            }
        }

        private async Task AuditLogAsync(string action, object data)
        {
            try
            {
                using (var scope = _scopeFactory.CreateScope())
                {
                    var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();
                    await auditTrail.LogAsync(action, data);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to write audit log for action {Action}", action);
            }
        }

        private string ResolvePoolId(CreditAllocationRequest request)
        {
            if (!string.IsNullOrEmpty(request.LiquidityPoolId))
            {
                return request.LiquidityPoolId;
            }

            if (BankToPoolMapping.TryGetValue(request.Bank, out var poolId))
            {
                return poolId;
            }

            foreach (var kvp in BankToPoolMapping)
            {
                if (request.Bank.Contains(kvp.Key, StringComparison.OrdinalIgnoreCase))
                {
                    return kvp.Value;
                }
            }

            return string.Empty; // Production: empty string return
        }
    }
}
