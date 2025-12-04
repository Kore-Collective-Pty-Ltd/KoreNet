using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public class LiquidityPoolRegistry : ILiquidityPoolRegistry
    {
        private readonly ILogger<LiquidityPoolRegistry> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ConcurrentDictionary<string, LiquidityPoolInfo> _pools;
        private readonly ConcurrentDictionary<string, List<CreditAllocationRecord>> _allocations;

        public LiquidityPoolRegistry(
            ILogger<LiquidityPoolRegistry> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _pools = new ConcurrentDictionary<string, LiquidityPoolInfo>();
            _allocations = new ConcurrentDictionary<string, List<CreditAllocationRecord>>();

            InitializeDefaultPools();
        }

        private void InitializeDefaultPools()
        {
            var defaultPools = new List<LiquidityPoolInfo>
            {
                new LiquidityPoolInfo
                {
                    PoolId = "FNB-20B-ZAR-POOL",
                    PoolName = "FNB 20B ZAR Liquidity Pool",
                    BankCode = "FNB",
                    BankName = "First National Bank",
                    SwiftCode = "FIRNZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 20_000_000_000m,
                    AvailableCapacity = 20_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "FNB-SOVEREIGN-VAULT-20B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "FNB 20B ZAR Liquidity Pool",
                        ["operator"] = "InstitutionalVaultController",
                        ["rollback_method"] = "Quantum Time-Lock Auto-Rollback"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ABSA-10B-ZAR-POOL",
                    PoolName = "ABSA 10B ZAR Sovereign Vault Pool",
                    BankCode = "ABSA",
                    BankName = "ABSA Bank Limited",
                    SwiftCode = "ABSAZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ABSA-SOVEREIGN-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "ABSA Sovereign Vault",
                        ["operator"] = "ABSASovereignVaultController",
                        ["branch_code"] = "632005"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "CAPITEC-5B-ZAR-POOL",
                    PoolName = "Capitec 5B ZAR Business Pool",
                    BankCode = "CAPITEC",
                    BankName = "Capitec Bank",
                    SwiftCode = "CABORAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "CAPITEC-BUSINESS-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Capitec Business Liquidity Pool",
                        ["operator"] = "CapitecBusinessVaultController"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "NEDBANK-10B-ZAR-POOL",
                    PoolName = "Nedbank 10B ZAR Corporate Pool",
                    BankCode = "NEDBANK",
                    BankName = "Nedbank Limited",
                    SwiftCode = "ABORAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "NEDBANK-CORPORATE-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Nedbank Corporate Liquidity Pool",
                        ["operator"] = "NedbankCorporateVaultController"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANDARD-BANK-15B-ZAR-POOL",
                    PoolName = "Standard Bank 15B ZAR Treasury Pool",
                    BankCode = "STANDARD",
                    BankName = "Standard Bank of South Africa",
                    SwiftCode = "SBZAZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 15_000_000_000m,
                    AvailableCapacity = 15_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANDARD-BANK-TREASURY-VAULT-15B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Standard Bank Treasury Pool",
                        ["operator"] = "StandardBankTreasuryController"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "INVESTEC-EUR-39.5T-POOL",
                    PoolName = "Investec 39.5T EUR Nostro Pool",
                    BankCode = "INVESTEC",
                    BankName = "Investec Bank Limited",
                    SwiftCode = "IVESZAJJXXX",
                    Currency = "EUR",
                    TotalCapacity = 39_500_000_000_000m,
                    AvailableCapacity = 39_500_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "INVESTEC-NOSTRO-EUR-39.5T",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Investec Nostro EUR Pool",
                        ["operator"] = "InvestecNostroController",
                        ["nostro_type"] = "INFINITY"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ABN-AMRO-10B-EUR-POOL",
                    PoolName = "ABN AMRO 10B EUR Liquidity Pool",
                    BankCode = "ABNAMRO",
                    BankName = "ABN AMRO Bank N.V.",
                    SwiftCode = "ABNANL2A",
                    Currency = "EUR",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ABN-AMRO-TREASURY-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "ABN AMRO Treasury Pool",
                        ["operator"] = "ABNAMROTreasuryController",
                        ["region"] = "Netherlands",
                        ["regulatory_jurisdiction"] = "EU"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "WISE-5B-MULTI-POOL",
                    PoolName = "Wise 5B Multi-Currency Liquidity Pool",
                    BankCode = "WISE",
                    BankName = "Wise Payments Limited",
                    SwiftCode = "TRABORAJJ",
                    Currency = "MULTI",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "WISE-MULTI-CURRENCY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Wise Multi-Currency Pool",
                        ["operator"] = "WisePaymentsController",
                        ["supported_currencies"] = "EUR,USD,GBP,ZAR,AUD,CAD,CHF,JPY,SGD,HKD",
                        ["settlement_type"] = "T+0",
                        ["api_integration"] = "WISE_API_V3"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "REVOLUT-5B-MULTI-POOL",
                    PoolName = "Revolut 5B Multi-Currency Liquidity Pool",
                    BankCode = "REVOLUT",
                    BankName = "Revolut Ltd",
                    SwiftCode = "REVOGB2L",
                    Currency = "MULTI",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "REVOLUT-MULTI-CURRENCY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Revolut Business Pool",
                        ["operator"] = "RevolutBusinessController",
                        ["supported_currencies"] = "EUR,USD,GBP,ZAR,AUD,CAD,CHF,JPY,SGD,HKD,PLN,CZK,SEK,NOK,DKK",
                        ["settlement_type"] = "T+0",
                        ["api_integration"] = "REVOLUT_BUSINESS_API_V2"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "CITIBANK-50B-USD-POOL",
                    PoolName = "Citibank 50B USD Global Liquidity Pool",
                    BankCode = "CITIBANK",
                    BankName = "Citibank N.A.",
                    SwiftCode = "CITIUS33",
                    Currency = "USD",
                    TotalCapacity = 50_000_000_000m,
                    AvailableCapacity = 50_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "CITIBANK-GLOBAL-TREASURY-VAULT-50B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Citibank Global Treasury Pool",
                        ["operator"] = "CitibankGlobalTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "JPM-100B-USD-POOL",
                    PoolName = "JP Morgan 100B USD Institutional Pool",
                    BankCode = "JPM",
                    BankName = "JPMorgan Chase Bank N.A.",
                    SwiftCode = "CHASUS33",
                    Currency = "USD",
                    TotalCapacity = 100_000_000_000m,
                    AvailableCapacity = 100_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "JPM-INSTITUTIONAL-VAULT-100B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "JP Morgan Institutional Pool",
                        ["operator"] = "JPMInstitutionalController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "FIDELITY-25B-USD-POOL",
                    PoolName = "Fidelity 25B USD Investment Pool",
                    BankCode = "FIDELITY",
                    BankName = "Fidelity Investments",
                    SwiftCode = "FIDEUS33",
                    Currency = "USD",
                    TotalCapacity = 25_000_000_000m,
                    AvailableCapacity = 25_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "FIDELITY-INVESTMENT-VAULT-25B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Fidelity Investment Pool",
                        ["operator"] = "FidelityInvestmentController",
                        ["region"] = "US",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BOFA-75B-USD-POOL",
                    PoolName = "Bank of America 75B USD Corporate Pool",
                    BankCode = "BOFA",
                    BankName = "Bank of America N.A.",
                    SwiftCode = "BOFAUS3N",
                    Currency = "USD",
                    TotalCapacity = 75_000_000_000m,
                    AvailableCapacity = 75_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BOFA-CORPORATE-VAULT-75B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank of America Corporate Pool",
                        ["operator"] = "BOFACorporateController",
                        ["region"] = "US",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BARCLAYS-30B-GBP-POOL",
                    PoolName = "Barclays 30B GBP UK Pool",
                    BankCode = "BARCLAYS",
                    BankName = "Barclays Bank PLC",
                    SwiftCode = "BABORAJJ",
                    Currency = "GBP",
                    TotalCapacity = 30_000_000_000m,
                    AvailableCapacity = 30_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BARCLAYS-UK-TREASURY-VAULT-30B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Barclays UK Treasury Pool",
                        ["operator"] = "BarclaysUKTreasuryController",
                        ["region"] = "UK",
                        ["regulatory_jurisdiction"] = "UK"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "HSBC-UK-40B-GBP-POOL",
                    PoolName = "HSBC UK 40B GBP Pool",
                    BankCode = "HSBC-UK",
                    BankName = "HSBC UK Bank PLC",
                    SwiftCode = "HBUKGB4B",
                    Currency = "GBP",
                    TotalCapacity = 40_000_000_000m,
                    AvailableCapacity = 40_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "HSBC-UK-TREASURY-VAULT-40B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "HSBC UK Treasury Pool",
                        ["operator"] = "HSBCUKTreasuryController",
                        ["region"] = "UK",
                        ["regulatory_jurisdiction"] = "UK"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BOC-HK-50B-HKD-POOL",
                    PoolName = "Bank of China HK 50B HKD Pool",
                    BankCode = "BOC-HK",
                    BankName = "Bank of China (Hong Kong) Limited",
                    SwiftCode = "BKCHHKHH",
                    Currency = "HKD",
                    TotalCapacity = 50_000_000_000m,
                    AvailableCapacity = 50_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BOC-HK-TREASURY-VAULT-50B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank of China HK Treasury Pool",
                        ["operator"] = "BOCHKTreasuryController",
                        ["region"] = "Hong Kong",
                        ["regulatory_jurisdiction"] = "HK"
                    }
                }
            };

            foreach (var pool in defaultPools)
            {
                _pools.TryAdd(pool.PoolId, pool);
                _allocations.TryAdd(pool.PoolId, new List<CreditAllocationRecord>());
            }

            _logger.LogInformation("Initialized {Count} default liquidity pools", defaultPools.Count);
        }

        public Task<LiquidityPoolInfo?> GetPoolAsync(string poolId, CancellationToken ct = default)
        {
            _pools.TryGetValue(poolId, out var pool);
            return Task.FromResult(pool);
        }

        public Task<LiquidityPoolInfo?> GetPoolByBankAsync(string bankCode, CancellationToken ct = default)
        {
            var pool = _pools.Values.FirstOrDefault(p => 
                p.BankCode.Equals(bankCode, StringComparison.OrdinalIgnoreCase) ||
                p.BankName.Contains(bankCode, StringComparison.OrdinalIgnoreCase));
            return Task.FromResult(pool);
        }

        public Task<IEnumerable<LiquidityPoolInfo>> GetAllPoolsAsync(CancellationToken ct = default)
        {
            return Task.FromResult(_pools.Values.AsEnumerable());
        }

        public async Task<LiquidityPoolInfo> RegisterOrUpdatePoolAsync(LiquidityPoolInfo pool, CancellationToken ct = default)
        {
            pool.UpdatedAt = DateTime.UtcNow;
            
            _pools.AddOrUpdate(pool.PoolId, pool, (key, existing) =>
            {
                existing.PoolName = pool.PoolName;
                existing.TotalCapacity = pool.TotalCapacity;
                existing.AvailableCapacity = pool.AvailableCapacity;
                existing.Status = pool.Status;
                existing.OmniVisionEnabled = pool.OmniVisionEnabled;
                existing.TreasuryAttached = pool.TreasuryAttached;
                existing.UpdatedAt = DateTime.UtcNow;
                return existing;
            });

            if (!_allocations.ContainsKey(pool.PoolId))
            {
                _allocations.TryAdd(pool.PoolId, new List<CreditAllocationRecord>());
            }

            await _auditTrail.LogAsync("LiquidityPoolRegistered", new
            {
                poolId = pool.PoolId,
                poolName = pool.PoolName,
                bankCode = pool.BankCode,
                totalCapacity = pool.TotalCapacity,
                currency = pool.Currency
            });

            _logger.LogInformation("Registered/Updated liquidity pool {PoolId} with capacity {Capacity} {Currency}",
                pool.PoolId, pool.TotalCapacity, pool.Currency);

            return pool;
        }

        public async Task<bool> ReserveCapacityAsync(string poolId, decimal amount, string allocationId, CancellationToken ct = default)
        {
            if (!_pools.TryGetValue(poolId, out var pool))
            {
                _logger.LogWarning("Pool {PoolId} not found for capacity reservation", poolId);
                return false;
            }

            if (pool.AvailableCapacity < amount)
            {
                _logger.LogWarning("Insufficient capacity in pool {PoolId}. Available: {Available}, Requested: {Requested}",
                    poolId, pool.AvailableCapacity, amount);
                return false;
            }

            pool.AvailableCapacity -= amount;
            pool.ReservedCapacity += amount;
            pool.UpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("LiquidityCapacityReserved", new
            {
                poolId,
                allocationId,
                amount,
                newAvailableCapacity = pool.AvailableCapacity,
                newReservedCapacity = pool.ReservedCapacity
            });

            _logger.LogInformation("Reserved {Amount} {Currency} from pool {PoolId} for allocation {AllocationId}",
                amount, pool.Currency, poolId, allocationId);

            return true;
        }

        public async Task<bool> ReleaseCapacityAsync(string poolId, decimal amount, string allocationId, CancellationToken ct = default)
        {
            if (!_pools.TryGetValue(poolId, out var pool))
            {
                _logger.LogWarning("Pool {PoolId} not found for capacity release", poolId);
                return false;
            }

            pool.AvailableCapacity += amount;
            pool.ReservedCapacity -= amount;
            pool.UpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("LiquidityCapacityReleased", new
            {
                poolId,
                allocationId,
                amount,
                newAvailableCapacity = pool.AvailableCapacity,
                newReservedCapacity = pool.ReservedCapacity
            });

            _logger.LogInformation("Released {Amount} {Currency} back to pool {PoolId} from allocation {AllocationId}",
                amount, pool.Currency, poolId, allocationId);

            return true;
        }

        public Task<LiquidityPoolSnapshot> GetPoolSnapshotAsync(string poolId, CancellationToken ct = default)
        {
            if (!_pools.TryGetValue(poolId, out var pool))
            {
                return Task.FromResult(new LiquidityPoolSnapshot
                {
                    PoolId = poolId,
                    Status = "NOT_FOUND"
                });
            }

            var allocations = _allocations.TryGetValue(poolId, out var allocs) ? allocs : new List<CreditAllocationRecord>();

            var snapshot = new LiquidityPoolSnapshot
            {
                PoolId = pool.PoolId,
                PoolName = pool.PoolName,
                TotalCapacity = pool.TotalCapacity,
                AvailableCapacity = pool.AvailableCapacity,
                ReservedCapacity = pool.ReservedCapacity,
                UtilizationRate = pool.UtilizationRate,
                ActiveAllocations = allocations.Count(a => a.AllocationStatus == "ACTIVE"),
                TotalAllocatedAmount = allocations.Where(a => a.AllocationStatus == "ACTIVE").Sum(a => a.Amount),
                SnapshotTimestamp = DateTime.UtcNow,
                Status = pool.Status
            };

            if (snapshot.UtilizationRate > 80)
            {
                snapshot.Warnings.Add("High utilization rate - consider increasing pool capacity");
            }

            if (snapshot.UtilizationRate > 95)
            {
                snapshot.Status = "WARNING";
                snapshot.Warnings.Add("Critical utilization rate - pool near capacity");
            }

            return Task.FromResult(snapshot);
        }

        public Task<IEnumerable<CreditAllocationRecord>> GetPoolAllocationsAsync(string poolId, CancellationToken ct = default)
        {
            if (_allocations.TryGetValue(poolId, out var allocations))
            {
                return Task.FromResult(allocations.AsEnumerable());
            }
            return Task.FromResult(Enumerable.Empty<CreditAllocationRecord>());
        }

        public void AddAllocationRecord(string poolId, CreditAllocationRecord record)
        {
            if (_allocations.TryGetValue(poolId, out var allocations))
            {
                allocations.Add(record);
            }
            else
            {
                _allocations.TryAdd(poolId, new List<CreditAllocationRecord> { record });
            }
        }
    }
}
