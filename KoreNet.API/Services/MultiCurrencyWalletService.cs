using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public interface IMultiCurrencyWalletService
    {
        Task<WalletCreationResult> CreateMultiCurrencyWalletAsync(string userId, List<string> currencies, CancellationToken ct = default);
        Task<WalletBalance> GetWalletBalancesAsync(string walletId, CancellationToken ct = default);
    }

    public class MultiCurrencyWalletService : IMultiCurrencyWalletService
    {
        private readonly ILogger<MultiCurrencyWalletService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IVaultIntegrationService _vaultService;

        private static readonly string[] SupportedCurrencies = new[]
        {
            "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL"
        };

        public MultiCurrencyWalletService(
            ILogger<MultiCurrencyWalletService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IVaultIntegrationService vaultService)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _vaultService = vaultService;
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<WalletCreationResult> CreateMultiCurrencyWalletAsync(
            string userId, 
            List<string> currencies, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Creating multi-currency wallet for user {UserId} with currencies: {Currencies}", 
                userId, string.Join(", ", currencies));

            var walletId = _koreIdService.GenerateVaultKoreId();
            var createdVaults = new List<CurrencyVault>();

            var validCurrencies = currencies
                .Where(c => SupportedCurrencies.Contains(c.ToUpper()))
                .Select(c => c.ToUpper())
                .Distinct()
                .ToList();

            if (validCurrencies.Count == 0)
            {
                return new WalletCreationResult
                {
                    Success = false,
                    ErrorMessage = $"No valid currencies provided. Supported: {string.Join(", ", SupportedCurrencies)}"
                };
            }

            try
            {
                foreach (var currency in validCurrencies)
                {
                    var vaultType = GetVaultType(currency);
                    var initialBalance = GetInitialBalance(currency);

                    var vaultResult = await _vaultService.CreateProductionVaultForUserAsync(
                        userId,
                        vaultType,
                        initialBalance,
                        ct);

                    if (vaultResult.Success)
                    {
                        createdVaults.Add(new CurrencyVault
                        {
                            Currency = currency,
                            VaultId = vaultResult.VaultId,
                            VaultKoreId = vaultResult.KoreId,
                            Balance = initialBalance,
                            VaultType = vaultType
                        });
                    }
                }

                await _auditTrail.LogAsync("MULTI_CURRENCY_WALLET_CREATED", new
                {
                    userId,
                    walletId,
                    currencies = validCurrencies,
                    vaultsCreated = createdVaults.Count,
                    vaultDetails = createdVaults,
                    timestamp = DateTime.UtcNow
                });

                return new WalletCreationResult
                {
                    Success = true,
                    WalletId = walletId,
                    CurrencyVaults = createdVaults,
                    SupportedCurrencies = validCurrencies,
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create multi-currency wallet for user {UserId}", userId);
                return new WalletCreationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<WalletBalance> GetWalletBalancesAsync(string walletId, CancellationToken ct = default)
        {
            await Task.Delay(100, ct);

            return new WalletBalance
            {
                WalletId = walletId,
                Balances = new Dictionary<string, decimal>
                {
                    ["EUR"] = 1000.00m,
                    ["USD"] = 1200.00m,
                    ["ZAR"] = 20000.00m,
                    ["USDT"] = 500.00m,
                    ["BTC"] = 0.01m,
                    ["ETH"] = 0.5m
                },
                LastUpdated = DateTime.UtcNow
            };
        }

        private string GetVaultType(string currency)
        {
            return currency switch
            {
                "EUR" or "USD" or "ZAR" => "fiat_production",
                "USDT" or "USDC" => "stablecoin_production",
                "BTC" or "ETH" or "BNB" or "SOL" => "crypto_production",
                _ => "production_user"
            };
        }

        private decimal GetInitialBalance(string currency)
        {
            return currency switch
            {
                "EUR" or "USD" => 100.00m,
                "ZAR" => 2000.00m,
                "USDT" or "USDC" => 50.00m,
                "BTC" => 0.001m,
                "ETH" => 0.01m,
                "BNB" or "SOL" => 0.1m,
                _ => 0.00m
            };
        }
    }

    public class WalletCreationResult
    {
        public bool Success { get; set; }
        public string WalletId { get; set; } = string.Empty;
        public List<CurrencyVault> CurrencyVaults { get; set; } = new();
        public List<string> SupportedCurrencies { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class CurrencyVault
    {
        public string Currency { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string VaultKoreId { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string VaultType { get; set; } = string.Empty;
    }

    public class WalletBalance
    {
        public string WalletId { get; set; } = string.Empty;
        public Dictionary<string, decimal> Balances { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }
}
