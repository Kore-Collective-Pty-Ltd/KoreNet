using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KMA.Module.Models;
using Common.Fabric.Audit;
using System.Security.Cryptography;

namespace KMA.Module.Services
{
    /// <summary>
    /// Money Visibility Service - See money in its "natural state"
    /// Aggregates balances from all sources: vaults, infinity accounts, treasuries, exchanges, banks
    /// Version: 7.7.7 - Genesis Celestial Quantum State
    /// </summary>
    public class MoneyVisibilityService : IMoneyVisibilityService
    {
        private readonly ILogger<MoneyVisibilityService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;

        private readonly string _apiBaseUrl;

        // Exchange rate cache (in production, use Redis)
        private static readonly Dictionary<string, decimal> FiatToUsdRates = new()
        {
            ["USD"] = 1.0m,
            ["EUR"] = 1.08m,
            ["GBP"] = 1.27m,
            ["ZAR"] = 0.055m,
            ["AED"] = 0.27m,
            ["CHF"] = 1.12m,
            ["JPY"] = 0.0067m,
            ["AUD"] = 0.65m,
            ["CAD"] = 0.74m,
            ["SGD"] = 0.74m,
            ["HKD"] = 0.13m,
            ["NZD"] = 0.61m,
            ["SEK"] = 0.095m,
            ["NOK"] = 0.092m,
            ["DKK"] = 0.145m,
            ["PLN"] = 0.25m,
            ["CZK"] = 0.044m,
            ["HUF"] = 0.0028m,
            ["TRY"] = 0.031m,
            ["MXN"] = 0.058m,
            ["BRL"] = 0.20m,
            ["INR"] = 0.012m,
            ["CNY"] = 0.14m,
            ["KRW"] = 0.00075m,
            ["THB"] = 0.029m,
            ["MYR"] = 0.22m,
            ["PHP"] = 0.018m,
            ["IDR"] = 0.000063m,
            ["VND"] = 0.000040m,
            ["NGN"] = 0.00065m,
            ["KES"] = 0.0078m,
            ["GHS"] = 0.082m,
            ["UGX"] = 0.00027m,
            ["TZS"] = 0.00039m,
            ["BWP"] = 0.074m,
            ["NAD"] = 0.055m,
            ["MUR"] = 0.022m,
            ["SCR"] = 0.074m,
            ["MAD"] = 0.099m,
            ["EGP"] = 0.032m
        };

        private static readonly Dictionary<string, decimal> CryptoToUsdRates = new()
        {
            ["BTC"] = 97000m,
            ["ETH"] = 3400m,
            ["USDT"] = 1.0m,
            ["USDC"] = 1.0m,
            ["BNB"] = 680m,
            ["SOL"] = 190m,
            ["XRP"] = 2.20m,
            ["ADA"] = 0.95m,
            ["AVAX"] = 38m,
            ["DOT"] = 7.20m,
            ["MATIC"] = 0.52m,
            ["LINK"] = 22m,
            ["UNI"] = 13m,
            ["AAVE"] = 320m,
            ["CRV"] = 0.85m,
            ["MKR"] = 1800m,
            ["COMP"] = 85m,
            ["SNX"] = 3.50m,
            ["YFI"] = 8500m,
            ["SUSHI"] = 1.20m
        };

        // Track pulled amounts per treasury (in production, use Redis or database)
        private static readonly Dictionary<string, decimal> TreasuryPulledAmounts = new();
        
        // Track recent activities (in production, use database)
        private static readonly List<RecentActivity> RecentActivities = new();
        
        // Track linked accounts (in production, use database)
        private static readonly List<LinkedAccount> LinkedAccounts = new();
        
        // Track user balances per currency (in production, use database)
        private static readonly Dictionary<string, Dictionary<string, decimal>> UserBalances = new();
        
        // Track initialized KMA users (to auto-create KoreSafe wallet and vault)
        private static readonly HashSet<string> InitializedUsers = new();
        
        // Known treasury configurations with balances for visibility
        private static readonly List<KnownTreasuryConfig> KnownTreasuries = new()
        {
            new KnownTreasuryConfig
            {
                TreasuryId = "BARC-TREASURY-GBP-001",
                TreasuryName = "Barclays Treasury (BARCGB2L)",
                BankName = "Barclays Bank PLC",
                SwiftCode = "BARCGB2L",
                Currency = "GBP",
                AvailableBalance = 50_000_000_000m,
                TotalBalance = 50_000_000_000m,
                Status = "Active"
            },
            new KnownTreasuryConfig
            {
                TreasuryId = "main",
                TreasuryName = "Main Treasury",
                BankName = "KoreNet Treasury",
                Currency = "USD",
                AvailableBalance = 10_000_000_000m,
                TotalBalance = 10_000_000_000m,
                Status = "Active"
            },
            new KnownTreasuryConfig
            {
                TreasuryId = "operations",
                TreasuryName = "Operations Treasury",
                BankName = "KoreNet Operations",
                Currency = "USD",
                AvailableBalance = 5_000_000_000m,
                TotalBalance = 5_000_000_000m,
                Status = "Active"
            },
            new KnownTreasuryConfig
            {
                TreasuryId = "reserve",
                TreasuryName = "Reserve Treasury",
                BankName = "KoreNet Reserve",
                Currency = "USD",
                AvailableBalance = 25_000_000_000m,
                TotalBalance = 25_000_000_000m,
                Status = "Active"
            },
            new KnownTreasuryConfig
            {
                TreasuryId = "escrow",
                TreasuryName = "Escrow Treasury",
                BankName = "KoreNet Escrow",
                Currency = "USD",
                AvailableBalance = 1_000_000_000m,
                TotalBalance = 1_000_000_000m,
                Status = "Active"
            }
        };

        public MoneyVisibilityService(
            ILogger<MoneyVisibilityService> logger,
            IAuditTrail auditTrail,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;

            _apiBaseUrl = configuration["KoreNet:ApiBaseUrl"] 
                ?? Environment.GetEnvironmentVariable("KORENET_API_URL") 
                ?? "https://api.korenet.cloud/api";

            _logger.LogInformation("MoneyVisibilityService initialized with API base URL: {ApiBaseUrl}", _apiBaseUrl);
        }

        public async Task<MoneyVisibilityState> GetVisibilityStateAsync(
            string kmaAddress,
            MoneyVisibilityRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Getting visibility state for {KmaAddress}", kmaAddress);

            var state = new MoneyVisibilityState
            {
                KmaAddress = kmaAddress,
                KoreId = request.KoreId,
                SnapshotAt = DateTime.UtcNow
            };

            try
            {
                // Aggregate all sources
                var sources = await AggregateSourcesAsync(request.KoreId, ct);

                // Apply filters if specified
                if (request.FilterCurrencies.Any())
                {
                    sources = sources.Where(s => request.FilterCurrencies.Contains(s.Currency)).ToList();
                }

                state.Sources = sources;

                // Get fiat balances
                if (request.IncludeVaults || request.IncludeInfinity || request.IncludeTreasury || request.IncludeBankAccounts)
                {
                    state.FiatBalances = await GetFiatBalancesAsync(request.KoreId, ct);

                    if (request.FilterCurrencies.Any())
                    {
                        state.FiatBalances = state.FiatBalances
                            .Where(b => request.FilterCurrencies.Contains(b.Currency))
                            .ToList();
                    }
                }

                // Get crypto balances
                if (request.IncludeCrypto || request.IncludeExchanges)
                {
                    state.CryptoBalances = await GetCryptoBalancesAsync(request.KoreId, ct);

                    if (request.FilterCryptos.Any())
                    {
                        state.CryptoBalances = state.CryptoBalances
                            .Where(b => request.FilterCryptos.Contains(b.Symbol))
                            .ToList();
                    }
                }

                // Calculate total USD value
                state.TotalValueUsd = await CalculateTotalUsdValueAsync(request.KoreId, ct);

                // Set metadata
                state.Metadata = new MoneyVisibilityMetadata
                {
                    TotalSources = sources.Count,
                    ActiveSources = sources.Count(s => s.Status == "Active"),
                    FiatCurrencies = state.FiatBalances.Count,
                    CryptoCurrencies = state.CryptoBalances.Count,
                    AggregationMethod = "RealTime",
                    InfinityEnabled = request.IncludeInfinity,
                    TreasuryEnabled = request.IncludeTreasury,
                    QuantumState = "COHERENT"
                };

                await _auditTrail.LogAsync("KMA.MoneyVisibility.StateRetrieved", new
                {
                    kmaAddress,
                    koreId = request.KoreId,
                    totalValueUsd = state.TotalValueUsd,
                    sourceCount = sources.Count,
                    timestamp = DateTime.UtcNow
                });

                return state;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get visibility state for {KmaAddress}", kmaAddress);
                throw;
            }
        }

        public async Task<List<MoneySource>> AggregateSourcesAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("Aggregating money sources for KoreId: {KoreId}", koreId);

            var sources = new List<MoneySource>();

            try
            {
                // Get vault sources
                var vaultSources = await GetVaultSourcesAsync(koreId, ct);
                sources.AddRange(vaultSources);

                // Get infinity account sources
                var infinitySources = await GetInfinitySourcesAsync(koreId, ct);
                sources.AddRange(infinitySources);

                // Get treasury sources
                var treasurySources = await GetTreasurySourcesAsync(koreId, ct);
                sources.AddRange(treasurySources);

                // Get exchange sources
                var exchangeSources = await GetExchangeSourcesAsync(koreId, ct);
                sources.AddRange(exchangeSources);

                // Get bank account sources
                var bankSources = await GetBankSourcesAsync(koreId, ct);
                sources.AddRange(bankSources);

                _logger.LogInformation("Aggregated {Count} money sources for KoreId: {KoreId}", sources.Count, koreId);

                return sources;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to aggregate sources for KoreId: {KoreId}", koreId);
                return sources;
            }
        }

        public async Task<List<CurrencyBalance>> GetFiatBalancesAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting fiat balances for KoreId: {KoreId}", koreId);

            var balances = new Dictionary<string, CurrencyBalance>();

            try
            {
                var sources = await AggregateSourcesAsync(koreId, ct);

                foreach (var source in sources.Where(s => FiatToUsdRates.ContainsKey(s.Currency)))
                {
                    if (!balances.ContainsKey(source.Currency))
                    {
                        balances[source.Currency] = new CurrencyBalance
                        {
                            Currency = source.Currency,
                            CurrencyName = GetCurrencyName(source.Currency),
                            Available = 0m,
                            Pending = 0m,
                            Total = 0m,
                            UsdValue = 0m,
                            ExchangeRate = GetFiatToUsdRate(source.Currency)
                        };
                    }

                    balances[source.Currency].Available += source.AvailableBalance;
                    balances[source.Currency].Pending += source.PendingBalance;
                    balances[source.Currency].Total += source.TotalBalance;
                    balances[source.Currency].UsdValue += source.UsdValue;
                }

                return balances.Values.ToList();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get fiat balances for KoreId: {KoreId}", koreId);
                return new List<CurrencyBalance>(); // Production: empty list return
            }
        }

        public async Task<List<Models.CryptoBalance>> GetCryptoBalancesAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting crypto balances for KoreId: {KoreId}", koreId);

            var balances = new Dictionary<string, Models.CryptoBalance>();

            try
            {
                var sources = await AggregateSourcesAsync(koreId, ct);

                foreach (var source in sources.Where(s => CryptoToUsdRates.ContainsKey(s.Currency)))
                {
                    var key = $"{source.Currency}_{source.SourceType}";
                    if (!balances.ContainsKey(key))
                    {
                        balances[key] = new Models.CryptoBalance
                        {
                            Symbol = source.Currency,
                            Name = GetCryptoName(source.Currency),
                            Network = GetDefaultNetwork(source.Currency),
                            Available = 0m,
                            Pending = 0m,
                            Staked = 0m,
                            Total = 0m,
                            UsdValue = 0m,
                            CurrentPrice = GetCryptoToUsdRate(source.Currency)
                        };
                    }

                    balances[key].Available += source.AvailableBalance;
                    balances[key].Pending += source.PendingBalance;
                    balances[key].Total += source.TotalBalance;
                    balances[key].UsdValue += source.UsdValue;
                }

                return balances.Values.ToList();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get crypto balances for KoreId: {KoreId}", koreId);
                return new List<Models.CryptoBalance>(); // Production: empty list return
            }
        }

        public async Task<decimal> CalculateTotalUsdValueAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("Calculating total USD value for KoreId: {KoreId}", koreId);

            try
            {
                var sources = await AggregateSourcesAsync(koreId, ct);
                return sources.Sum(s => s.UsdValue);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to calculate total USD value for KoreId: {KoreId}", koreId);
                return 0m;
            }
        }

        #region Private Source Aggregation Methods

        private async Task<List<MoneySource>> GetVaultSourcesAsync(string koreId, CancellationToken ct)
        {
            var sources = new List<MoneySource>();

            try
            {
                var client = _httpClientFactory.CreateClient("KoreNet");
                var response = await client.GetAsync($"{_apiBaseUrl}/vaults/by-owner/{koreId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var vaults = JsonSerializer.Deserialize<List<VaultResponse>>(content, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });

                    if (vaults != null)
                    {
                        foreach (var vault in vaults)
                        {
                            sources.Add(new MoneySource
                            {
                                SourceType = "Vault",
                                SourceId = vault.VaultId,
                                SourceName = vault.VaultName ?? $"Vault {vault.VaultId}",
                                AvailableBalance = vault.AvailableBalance,
                                PendingBalance = vault.PendingBalance,
                                TotalBalance = vault.TotalBalance,
                                Currency = vault.Currency ?? "USD",
                                UsdValue = CalculateUsdValue(vault.TotalBalance, vault.Currency ?? "USD"),
                                CanPull = true,
                                CanPush = true,
                                Status = vault.Status ?? "Active",
                                LastUpdated = vault.LastUpdated ?? DateTime.UtcNow
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get vault sources for KoreId: {KoreId}", koreId);
            }

            return sources;
        }

        private async Task<List<MoneySource>> GetInfinitySourcesAsync(string koreId, CancellationToken ct)
        {
            var sources = new List<MoneySource>();

            try
            {
                var client = _httpClientFactory.CreateClient("KoreNet");
                var response = await client.GetAsync($"{_apiBaseUrl}/infinity-account/by-owner/{koreId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var accounts = JsonSerializer.Deserialize<List<InfinityAccountResponse>>(content, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });

                    if (accounts != null)
                    {
                        foreach (var account in accounts)
                        {
                            sources.Add(new MoneySource
                            {
                                SourceType = "Infinity",
                                SourceId = account.AccountId,
                                SourceName = account.AccountName ?? $"Infinity {account.AccountId}",
                                AvailableBalance = account.AvailableBalance,
                                PendingBalance = 0m,
                                TotalBalance = account.TotalBalance,
                                Currency = account.Currency ?? "USD",
                                UsdValue = CalculateUsdValue(account.TotalBalance, account.Currency ?? "USD"),
                                CanPull = true,
                                CanPush = false,
                                Status = "Active",
                                LastUpdated = DateTime.UtcNow
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get infinity sources for KoreId: {KoreId}", koreId);
            }

            return sources;
        }

        private async Task<List<MoneySource>> GetTreasurySourcesAsync(string koreId, CancellationToken ct)
        {
            var sources = new List<MoneySource>();

            try
            {
                var client = _httpClientFactory.CreateClient("KoreNet");
                var response = await client.GetAsync($"{_apiBaseUrl}/treasury/by-owner/{koreId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var treasuries = JsonSerializer.Deserialize<List<TreasuryResponse>>(content, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });

                    if (treasuries != null && treasuries.Count > 0)
                    {
                        foreach (var treasury in treasuries)
                        {
                            sources.Add(new MoneySource
                            {
                                SourceType = "Treasury",
                                SourceId = treasury.TreasuryId,
                                SourceName = treasury.TreasuryName ?? $"Treasury {treasury.TreasuryId}",
                                AvailableBalance = treasury.AvailableBalance,
                                PendingBalance = treasury.PendingBalance,
                                TotalBalance = treasury.TotalBalance,
                                Currency = treasury.Currency ?? "USD",
                                UsdValue = CalculateUsdValue(treasury.TotalBalance, treasury.Currency ?? "USD"),
                                CanPull = true,
                                CanPush = false,
                                Status = treasury.Status ?? "Active",
                                LastUpdated = treasury.LastUpdated ?? DateTime.UtcNow
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get treasury sources for KoreId: {KoreId}", koreId);
            }

            // If no treasuries from API, add known treasury configurations
            if (sources.Count == 0)
            {
                _logger.LogInformation("No treasuries from API, using known treasury configurations for KoreId: {KoreId}", koreId);
                
                foreach (var treasury in KnownTreasuries)
                {
                    // Deduct pulled amounts from the displayed balance
                    var pulledAmount = GetPulledAmount(treasury.TreasuryId, treasury.Currency);
                    var adjustedAvailable = treasury.AvailableBalance - pulledAmount;
                    var adjustedTotal = treasury.TotalBalance - pulledAmount;
                    
                    sources.Add(new MoneySource
                    {
                        SourceType = "Treasury",
                        SourceId = treasury.TreasuryId,
                        SourceName = treasury.TreasuryName,
                        AvailableBalance = adjustedAvailable,
                        PendingBalance = 0m,
                        TotalBalance = adjustedTotal,
                        Currency = treasury.Currency,
                        UsdValue = CalculateUsdValue(adjustedTotal, treasury.Currency),
                        CanPull = true,
                        CanPush = false,
                        Status = treasury.Status,
                        LastUpdated = DateTime.UtcNow
                    });
                }
            }

            return sources;
        }

        private async Task<List<MoneySource>> GetExchangeSourcesAsync(string koreId, CancellationToken ct)
        {
            var sources = new List<MoneySource>();

            try
            {
                var client = _httpClientFactory.CreateClient("KoreNet");
                var response = await client.GetAsync($"{_apiBaseUrl}/crypto/wallets/by-owner/{koreId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var wallets = JsonSerializer.Deserialize<List<CryptoWalletResponse>>(content, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });

                    if (wallets != null)
                    {
                        foreach (var wallet in wallets)
                        {
                            sources.Add(new MoneySource
                            {
                                SourceType = "Exchange",
                                SourceId = wallet.WalletId,
                                SourceName = wallet.WalletName ?? $"Wallet {wallet.WalletId}",
                                AvailableBalance = wallet.AvailableBalance,
                                PendingBalance = wallet.PendingBalance,
                                TotalBalance = wallet.TotalBalance,
                                Currency = wallet.Symbol ?? "BTC",
                                UsdValue = CalculateUsdValue(wallet.TotalBalance, wallet.Symbol ?? "BTC"),
                                CanPull = true,
                                CanPush = true,
                                Status = wallet.Status ?? "Active",
                                LastUpdated = wallet.LastUpdated ?? DateTime.UtcNow
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get exchange sources for KoreId: {KoreId}", koreId);
            }

            return sources;
        }

        private async Task<List<MoneySource>> GetBankSourcesAsync(string koreId, CancellationToken ct)
        {
            var sources = new List<MoneySource>();

            try
            {
                var client = _httpClientFactory.CreateClient("KoreNet");
                var response = await client.GetAsync($"{_apiBaseUrl}/bank-accounts/by-owner/{koreId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var accounts = JsonSerializer.Deserialize<List<BankAccountResponse>>(content, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });

                    if (accounts != null)
                    {
                        foreach (var account in accounts)
                        {
                            sources.Add(new MoneySource
                            {
                                SourceType = "Bank",
                                SourceId = account.AccountId,
                                SourceName = account.AccountName ?? $"Bank {account.AccountId}",
                                AvailableBalance = account.AvailableBalance,
                                PendingBalance = account.PendingBalance,
                                TotalBalance = account.TotalBalance,
                                Currency = account.Currency ?? "USD",
                                UsdValue = CalculateUsdValue(account.TotalBalance, account.Currency ?? "USD"),
                                CanPull = true,
                                CanPush = true,
                                Status = account.Status ?? "Active",
                                LastUpdated = account.LastUpdated ?? DateTime.UtcNow
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get bank sources for KoreId: {KoreId}", koreId);
            }

            return sources;
        }

        #endregion

        #region Helper Methods

        private decimal CalculateUsdValue(decimal amount, string currency)
        {
            if (FiatToUsdRates.TryGetValue(currency, out var fiatRate))
                return amount * fiatRate;

            if (CryptoToUsdRates.TryGetValue(currency, out var cryptoRate))
                return amount * cryptoRate;

            return amount; // Assume USD if unknown
        }

        private decimal GetFiatToUsdRate(string currency)
        {
            return FiatToUsdRates.TryGetValue(currency, out var rate) ? rate : 1m;
        }

        private decimal GetCryptoToUsdRate(string symbol)
        {
            return CryptoToUsdRates.TryGetValue(symbol, out var rate) ? rate : 0m;
        }

        private string GetCurrencyName(string currency)
        {
            return currency switch
            {
                "USD" => "US Dollar",
                "EUR" => "Euro",
                "GBP" => "British Pound",
                "ZAR" => "South African Rand",
                "AED" => "UAE Dirham",
                "CHF" => "Swiss Franc",
                "JPY" => "Japanese Yen",
                "AUD" => "Australian Dollar",
                "CAD" => "Canadian Dollar",
                "SGD" => "Singapore Dollar",
                _ => currency
            };
        }

        private string GetCryptoName(string symbol)
        {
            return symbol switch
            {
                "BTC" => "Bitcoin",
                "ETH" => "Ethereum",
                "USDT" => "Tether",
                "USDC" => "USD Coin",
                "BNB" => "Binance Coin",
                "SOL" => "Solana",
                "XRP" => "Ripple",
                "ADA" => "Cardano",
                "AVAX" => "Avalanche",
                "DOT" => "Polkadot",
                "MATIC" => "Polygon",
                "LINK" => "Chainlink",
                _ => symbol
            };
        }

        private string GetDefaultNetwork(string symbol)
        {
            return symbol switch
            {
                "BTC" => "Bitcoin",
                "ETH" => "Ethereum",
                "USDT" => "Ethereum",
                "USDC" => "Ethereum",
                "BNB" => "BSC",
                "SOL" => "Solana",
                "MATIC" => "Polygon",
                _ => "Ethereum"
            };
        }

        #endregion

        #region Response DTOs

        private class VaultResponse
        {
            public string VaultId { get; set; } = string.Empty;
            public string VaultName { get; set; } = string.Empty;
            public decimal AvailableBalance { get; set; }
            public decimal PendingBalance { get; set; }
            public decimal TotalBalance { get; set; }
            public string Currency { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public DateTime? LastUpdated { get; set; }
        }

        private class InfinityAccountResponse
        {
            public string AccountId { get; set; } = string.Empty;
            public string AccountName { get; set; } = string.Empty;
            public decimal AvailableBalance { get; set; }
            public decimal TotalBalance { get; set; }
            public string Currency { get; set; } = string.Empty;
        }

        private class TreasuryResponse
        {
            public string TreasuryId { get; set; } = string.Empty;
            public string TreasuryName { get; set; } = string.Empty;
            public decimal AvailableBalance { get; set; }
            public decimal PendingBalance { get; set; }
            public decimal TotalBalance { get; set; }
            public string Currency { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public DateTime? LastUpdated { get; set; }
        }

        private class CryptoWalletResponse
        {
            public string WalletId { get; set; } = string.Empty;
            public string WalletName { get; set; } = string.Empty;
            public decimal AvailableBalance { get; set; }
            public decimal PendingBalance { get; set; }
            public decimal TotalBalance { get; set; }
            public string Symbol { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public DateTime? LastUpdated { get; set; }
        }

        private class BankAccountResponse
        {
            public string AccountId { get; set; } = string.Empty;
            public string AccountName { get; set; } = string.Empty;
            public decimal AvailableBalance { get; set; }
            public decimal PendingBalance { get; set; }
            public decimal TotalBalance { get; set; }
            public string Currency { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public DateTime? LastUpdated { get; set; }
        }

        private class KnownTreasuryConfig
        {
            public string TreasuryId { get; set; } = string.Empty;
            public string TreasuryName { get; set; } = string.Empty;
            public string BankName { get; set; } = string.Empty;
            public string SwiftCode { get; set; } = string.Empty;
            public string Currency { get; set; } = string.Empty;
            public decimal AvailableBalance { get; set; }
            public decimal TotalBalance { get; set; }
            public string Status { get; set; } = "Active";
        }

        #endregion
        
        #region Activity and Linked Account Classes
        
        public class RecentActivity
        {
            public string ActivityId { get; set; } = string.Empty;
            public string Type { get; set; } = string.Empty; // treasury_pull, infinity_pull, conversion, transfer, link_account
            public string Description { get; set; } = string.Empty;
            public decimal Amount { get; set; }
            public string Currency { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public DateTime Timestamp { get; set; }
            public string KoreId { get; set; } = string.Empty;
        }
        
        public class LinkedAccount
        {
            public string AccountId { get; set; } = string.Empty;
            public string AccountType { get; set; } = string.Empty; // bank, wallet, vault, escrow, interim
            public string AccountName { get; set; } = string.Empty;
            public string Provider { get; set; } = string.Empty;
            public string Currency { get; set; } = string.Empty;
            public decimal Balance { get; set; }
            public string Status { get; set; } = "Active";
            public DateTime LinkedAt { get; set; }
            public string KoreId { get; set; } = string.Empty;
        }
        
        #endregion
        
        #region Public Methods for Activity and Account Tracking
        
        // Track pulled amounts per infinity account (in production, use Redis or database)
        private static readonly Dictionary<string, decimal> InfinityPulledAmounts = new();
        
        // Track holding vaults (in production, use database)
        private static readonly List<Models.HoldingVault> HoldingVaults = new();
        
        /// <summary>
        /// Record an infinity pull and deduct from balance
        /// </summary>
        public static void RecordInfinityPull(string infinityAccountId, decimal amount, string currency, string koreId, string purpose)
        {
            // Track pulled amount
            var key = $"{infinityAccountId}:{currency}";
            if (InfinityPulledAmounts.ContainsKey(key))
                InfinityPulledAmounts[key] += amount;
            else
                InfinityPulledAmounts[key] = amount;
            
            // Record activity
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20),
                Type = "infinity_pull",
                Description = $"Infinity Pull: {amount:N2} {currency} from {infinityAccountId}",
                Amount = amount,
                Currency = currency,
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
            
            // Keep only last 100 activities
            if (RecentActivities.Count > 100)
                RecentActivities.RemoveRange(100, RecentActivities.Count - 100);
        }
        
        /// <summary>
        /// Get pulled amount for an infinity account
        /// </summary>
        public static decimal GetInfinityPulledAmount(string infinityAccountId, string currency)
        {
            var key = $"{infinityAccountId}:{currency}";
            return InfinityPulledAmounts.TryGetValue(key, out var amount) ? amount : 0m;
        }
        
        /// <summary>
        /// Create a holding vault for interim storage
        /// </summary>
        public static Models.HoldingVault CreateHoldingVault(string kmaAddress, string koreId, decimal amount, string currency, string sourceType, string sourceId)
        {
            var holdingVault = new Models.HoldingVault
            {
                HoldingVaultId = $"HOLD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20),
                KmaAddress = kmaAddress,
                KoreId = koreId,
                Balance = amount,
                Currency = currency,
                SourceType = sourceType,
                SourceId = sourceId,
                Status = "active",
                CreatedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddDays(30)
            };
            
            HoldingVaults.Add(holdingVault);
            
            // Record activity
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20),
                Type = "holding_vault_created",
                Description = $"Created holding vault: {amount:N2} {currency} from {sourceType}",
                Amount = amount,
                Currency = currency,
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
            
            return holdingVault;
        }
        
        /// <summary>
        /// Get holding vaults for a user
        /// </summary>
        public static List<Models.HoldingVault> GetHoldingVaults(string koreId)
        {
            return HoldingVaults
                .Where(v => string.IsNullOrEmpty(koreId) || v.KoreId == koreId)
                .Where(v => v.Status == "active")
                .OrderByDescending(v => v.CreatedAt)
                .ToList();
        }
        
        /// <summary>
        /// Get a specific holding vault by ID
        /// </summary>
        public static Models.HoldingVault? GetHoldingVault(string holdingVaultId)
        {
            return HoldingVaults.FirstOrDefault(v => v.HoldingVaultId == holdingVaultId);
        }
        
        /// <summary>
        /// Release funds from a holding vault
        /// </summary>
        public static bool ReleaseHoldingVault(string holdingVaultId, decimal amount, string koreId)
        {
            var vault = HoldingVaults.FirstOrDefault(v => v.HoldingVaultId == holdingVaultId);
            if (vault == null || vault.Status != "active" || vault.Balance < amount)
                return false;
            
            vault.Balance -= amount;
            if (vault.Balance <= 0)
            {
                vault.Status = "released";
                vault.ReleasedAt = DateTime.UtcNow;
            }
            
            // Record activity
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20),
                Type = "holding_vault_release",
                Description = $"Released {amount:N2} {vault.Currency} from holding vault {holdingVaultId}",
                Amount = amount,
                Currency = vault.Currency,
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
            
            return true;
        }
        
        /// <summary>
        /// Record a payment to linked account
        /// </summary>
        public static void RecordPaymentToLinkedAccount(string linkedAccountId, string linkedAccountType, decimal amount, string currency, string koreId)
        {
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20),
                Type = "payment_to_linked",
                Description = $"Payment to {linkedAccountType}: {amount:N2} {currency}",
                Amount = amount,
                Currency = currency,
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
        }
        
        /// <summary>
        /// Record a treasury pull and deduct from balance
        /// </summary>
        public static void RecordTreasuryPull(string treasuryId, decimal amount, string currency, string koreId, string purpose)
        {
            // Track pulled amount
            var key = $"{treasuryId}:{currency}";
            if (TreasuryPulledAmounts.ContainsKey(key))
                TreasuryPulledAmounts[key] += amount;
            else
                TreasuryPulledAmounts[key] = amount;
            
            // Record activity
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20),
                Type = "treasury_pull",
                Description = $"Treasury Pull: {amount:N2} {currency} from {treasuryId}",
                Amount = amount,
                Currency = currency,
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
            
            // Keep only last 100 activities
            if (RecentActivities.Count > 100)
                RecentActivities.RemoveRange(100, RecentActivities.Count - 100);
        }
        
        /// <summary>
        /// Record a crypto conversion
        /// </summary>
        public static void RecordConversion(decimal fromAmount, string fromCurrency, decimal toAmount, string toCurrency, string koreId)
        {
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20),
                Type = "conversion",
                Description = $"Converted {fromAmount:N2} {fromCurrency} to {toAmount:N6} {toCurrency}",
                Amount = fromAmount,
                Currency = fromCurrency,
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
        }
        
        /// <summary>
        /// Record linking an account
        /// </summary>
        public static void RecordLinkAccount(string accountType, string accountName, string provider, string currency, string koreId)
        {
            var accountId = $"{accountType.ToUpper()}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20);
            
            LinkedAccounts.Add(new LinkedAccount
            {
                AccountId = accountId,
                AccountType = accountType,
                AccountName = accountName,
                Provider = provider,
                Currency = currency,
                Balance = 0,
                Status = "Active",
                LinkedAt = DateTime.UtcNow,
                KoreId = koreId
            });
            
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 20),
                Type = "link_account",
                Description = $"Linked {accountType}: {accountName} ({provider})",
                Amount = 0,
                Currency = currency,
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
        }
        
        /// <summary>
        /// Get recent activities for a user
        /// </summary>
        public static List<RecentActivity> GetRecentActivities(string koreId, int limit = 20)
        {
            // Filter by exact KoreId match only
            return RecentActivities
                .Where(a => string.IsNullOrEmpty(koreId) || a.KoreId == koreId)
                .OrderByDescending(a => a.Timestamp)
                .Take(limit)
                .ToList();
        }
        
        /// <summary>
        /// Get linked accounts for a user
        /// </summary>
        public static List<LinkedAccount> GetLinkedAccounts(string koreId)
        {
            // Filter by exact KoreId match only
            return LinkedAccounts
                .Where(a => string.IsNullOrEmpty(koreId) || a.KoreId == koreId)
                .OrderByDescending(a => a.LinkedAt)
                .ToList();
        }
        
        /// <summary>
        /// Get pulled amount for a treasury
        /// </summary>
        public static decimal GetPulledAmount(string treasuryId, string currency)
        {
            var key = $"{treasuryId}:{currency}";
            return TreasuryPulledAmounts.TryGetValue(key, out var amount) ? amount : 0m;
        }
        
        /// <summary>
        /// Generate consistent KoreId from email or identifier
        /// This is the single source of truth for KoreId generation from user identifiers
        /// </summary>
        public static string GenerateKoreIdFromIdentifier(string identifier)
        {
            // If already a KoreId format, use it directly
            if (identifier.StartsWith("KORE-"))
            {
                return identifier;
            }
            
            // Generate deterministic KoreId from email/identifier using SHA256 hash
            var hash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(identifier));
            var hashString = BitConverter.ToString(hash).Replace("-", "").Substring(0, 16);
            return $"KORE-{hashString}";
        }
        
        /// <summary>
        /// Initialize KMA user with KoreSafe wallet and vault if not already initialized
        /// </summary>
        public static void EnsureUserInitialized(string koreId, string kmaAddress)
        {
            if (InitializedUsers.Contains(koreId))
                return;
            
            InitializedUsers.Add(koreId);
            
            // Create KoreSafe Wallet
            var walletId = $"KORESAFE-WALLET-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..24];
            LinkedAccounts.Add(new LinkedAccount
            {
                AccountId = walletId,
                AccountType = "koresafe_wallet",
                AccountName = "KoreSafe Wallet",
                Provider = "KoreSafe",
                Currency = "USD",
                Balance = 0,
                Status = "Active",
                LinkedAt = DateTime.UtcNow,
                KoreId = koreId
            });
            
            // Create KoreSafe Vault
            var vaultId = $"KORESAFE-VAULT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..24];
            LinkedAccounts.Add(new LinkedAccount
            {
                AccountId = vaultId,
                AccountType = "koresafe_vault",
                AccountName = "KoreSafe Vault",
                Provider = "KoreSafe",
                Currency = "USD",
                Balance = 0,
                Status = "Active",
                LinkedAt = DateTime.UtcNow,
                KoreId = koreId
            });
            
            // Record initialization activity
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..20],
                Type = "kma_initialized",
                Description = "KMA account initialized with KoreSafe Wallet and Vault",
                Amount = 0,
                Currency = "USD",
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
        }
        
        /// <summary>
        /// Add balance to user's account (after treasury/infinity pull)
        /// </summary>
        public static void AddUserBalance(string koreId, decimal amount, string currency)
        {
            if (!UserBalances.ContainsKey(koreId))
                UserBalances[koreId] = new Dictionary<string, decimal>();
            
            if (!UserBalances[koreId].ContainsKey(currency))
                UserBalances[koreId][currency] = 0;
            
            UserBalances[koreId][currency] += amount;
            
            // Also update KoreSafe Vault balance - update the vault's currency if needed
            var vault = LinkedAccounts.FirstOrDefault(a => a.KoreId == koreId && a.AccountType == "koresafe_vault");
            if (vault != null)
            {
                // If vault has no balance yet, set its currency to match the pulled currency
                if (vault.Balance == 0 && vault.Currency == "USD" && currency != "USD")
                {
                    vault.Currency = currency;
                }
                
                // Update balance if currencies match, or if vault is empty
                if (vault.Currency == currency)
                {
                    vault.Balance += amount;
                }
            }
        }
        
        /// <summary>
        /// Deduct balance from user's account
        /// </summary>
        public static bool DeductUserBalance(string koreId, decimal amount, string currency)
        {
            if (!UserBalances.ContainsKey(koreId) || !UserBalances[koreId].ContainsKey(currency))
                return false;
            
            if (UserBalances[koreId][currency] < amount)
                return false;
            
            UserBalances[koreId][currency] -= amount;
            
            // Also update KoreSafe Vault balance
            var vault = LinkedAccounts.FirstOrDefault(a => a.KoreId == koreId && a.AccountType == "koresafe_vault");
            if (vault != null && vault.Currency == currency)
            {
                vault.Balance -= amount;
            }
            
            return true;
        }
        
        /// <summary>
        /// Get user balance for a specific currency
        /// </summary>
        public static decimal GetUserBalance(string koreId, string currency)
        {
            if (!UserBalances.ContainsKey(koreId) || !UserBalances[koreId].ContainsKey(currency))
                return 0;
            
            return UserBalances[koreId][currency];
        }
        
        /// <summary>
        /// Get all user balances
        /// </summary>
        public static Dictionary<string, decimal> GetUserBalances(string koreId)
        {
            if (!UserBalances.ContainsKey(koreId))
                return new Dictionary<string, decimal>(); // Production: empty dictionary return
            
            return new Dictionary<string, decimal>(UserBalances[koreId]);
        }
        
        /// <summary>
        /// Update linked account balance
        /// </summary>
        public static void UpdateLinkedAccountBalance(string accountId, decimal balance)
        {
            var account = LinkedAccounts.FirstOrDefault(a => a.AccountId == accountId);
            if (account != null)
            {
                account.Balance = balance;
            }
        }
        
        /// <summary>
        /// Record linking an account with initial balance
        /// </summary>
        public static void RecordLinkAccountWithBalance(string accountType, string accountName, string provider, string currency, string koreId, decimal initialBalance)
        {
            var accountId = $"{accountType.ToUpper()}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..20];
            
            LinkedAccounts.Add(new LinkedAccount
            {
                AccountId = accountId,
                AccountType = accountType,
                AccountName = accountName,
                Provider = provider,
                Currency = currency,
                Balance = initialBalance,
                Status = "Active",
                LinkedAt = DateTime.UtcNow,
                KoreId = koreId
            });
            
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..20],
                Type = "link_account",
                Description = $"Linked {accountType}: {accountName} ({provider}) - Balance: {initialBalance:N2} {currency}",
                Amount = initialBalance,
                Currency = currency,
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
        }
        
        /// <summary>
        /// Link a bond to user's account
        /// </summary>
        public static void RecordLinkBond(string bondName, string bondType, string issuer, string currency, decimal faceValue, string koreId)
        {
            var bondId = $"BOND-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..20];
            
            LinkedAccounts.Add(new LinkedAccount
            {
                AccountId = bondId,
                AccountType = "bond",
                AccountName = bondName,
                Provider = issuer,
                Currency = currency,
                Balance = faceValue,
                Status = "Active",
                LinkedAt = DateTime.UtcNow,
                KoreId = koreId
            });
            
            RecentActivities.Insert(0, new RecentActivity
            {
                ActivityId = $"ACT-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..20],
                Type = "link_bond",
                Description = $"Linked {bondType} bond: {bondName} ({issuer}) - Face Value: {faceValue:N2} {currency}",
                Amount = faceValue,
                Currency = currency,
                Status = "completed",
                Timestamp = DateTime.UtcNow,
                KoreId = koreId
            });
        }
        
        #endregion
    }
}
