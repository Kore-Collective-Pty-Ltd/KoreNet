using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IValeLiquidityBridgeService
    {
        Task<ValeBridgeResult> RouteThroughLiquidityBridgeAsync(string fromVaultId, double amount, string currency);
        Task<ValeFiatToCryptoResult> ConvertFiatToCryptoAsync(string sourceBank, decimal fiatAmount, string fiatCurrency, double cryptoAmount, string cryptoCurrency);
        Task<ValeTransferStatus> GetTransferStatusAsync(string transferId);
    }

    public class ValeLiquidityBridgeService : IValeLiquidityBridgeService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly ILogger<ValeLiquidityBridgeService> _logger;
        private readonly string _valeEndpoint;
        private readonly Dictionary<string, string> _bankEndpoints;

        public ValeLiquidityBridgeService(
            HttpClient httpClient,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            ILogger<ValeLiquidityBridgeService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _logger = logger;

            // PRODUCTION ENFORCEMENT: All Vale endpoints must be explicitly configured
            _valeEndpoint = _configuration["Vale:Endpoint"] 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Vale:Endpoint must be configured."); // Production: operation guard
            
            _bankEndpoints = new Dictionary<string, string>
            {
                ["citibank"] = _configuration["Vale:CitibankEndpoint"] 
                    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Vale:CitibankEndpoint must be configured."),
                ["capitec"] = _configuration["Vale:CapitecEndpoint"] 
                    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Vale:CapitecEndpoint must be configured."),
                ["jpmorgan"] = _configuration["Vale:JPMorganEndpoint"] 
                    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Vale:JPMorganEndpoint must be configured."),
                ["boc"] = _configuration["Vale:BOCEndpoint"] 
                    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Vale:BOCEndpoint must be configured.")
            };
        }

        public async Task<ValeBridgeResult> RouteThroughLiquidityBridgeAsync(string fromVaultId, double amount, string currency)
        {
            try
            {
                _logger.LogInformation("Routing through Vale liquidity bridge: {Amount} {Currency} from {VaultId}", 
                    amount, currency, fromVaultId);

                var route = DetermineOptimalRoute(amount, currency);
                var liquidityProvider = route.Contains("BOC") ? "Bank of China" : "Multi-Bank Pool";

                await _auditTrail.LogAsync("ValeLiquidityBridgeRouting", new
                {
                    FromVaultId = fromVaultId,
                    Amount = amount,
                    Currency = currency,
                    Route = route,
                    LiquidityProvider = liquidityProvider,
                    Timestamp = DateTime.UtcNow
                });

                var routingPayload = new
                {
                    vaultId = fromVaultId,
                    amount = amount,
                    currency = currency,
                    route = route,
                    liquidityProvider = liquidityProvider,
                    mode = "PRODUCTION"
                };

                var jsonContent = JsonSerializer.Serialize(routingPayload);
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_valeEndpoint}/api/liquidity/route", content);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    if (result.ValueKind != JsonValueKind.Object ||
                        !result.TryGetProperty("transactionId", out var receipt) ||
                        receipt.ValueKind != JsonValueKind.String ||
                        string.IsNullOrWhiteSpace(receipt.GetString()) ||
                        (result.TryGetProperty("success", out var upstreamSuccess) &&
                         upstreamSuccess.ValueKind == JsonValueKind.False))
                    {
                        _logger.LogError("Vale upstream returned no authenticated transaction reference or refused the operation.");
                        return new ValeBridgeResult { Success = false, Error = "VALE_REFERENCE_UNVERIFIED" };
                    }
                    var verifiedReference = receipt.GetString()!;

                    await _auditTrail.LogAsync("ValeLiquidityBridgeRouted", new
                    {
                        FromVaultId = fromVaultId,
                        Route = route,
                        LiquidityProvider = liquidityProvider,
                        Status = "success",
                        Timestamp = DateTime.UtcNow
                    });

                    return new ValeBridgeResult
                    {
                        Success = true,
                        Route = route,
                        LiquidityProvider = liquidityProvider,
                        TransactionId = verifiedReference
                    };
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    _logger.LogError("Vale liquidity bridge routing failed: {Error}", errorContent);
                    
                    return new ValeBridgeResult
                    {
                        Success = false,
                        Error = $"Routing failed: {errorContent}"
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Vale liquidity bridge routing error");
                throw;
            }
        }

        public async Task<ValeFiatToCryptoResult> ConvertFiatToCryptoAsync(
            string sourceBank, 
            decimal fiatAmount, 
            string fiatCurrency, 
            double cryptoAmount, 
            string cryptoCurrency)
        {
            try
            {
                _logger.LogInformation("Vale fiat-to-crypto conversion: {FiatAmount} {FiatCurrency} to {CryptoAmount} {CryptoCurrency} via {SourceBank}", 
                    fiatAmount, fiatCurrency, cryptoAmount, cryptoCurrency, sourceBank);

                var route = DetermineConversionRoute(sourceBank, fiatCurrency, cryptoCurrency);
                var exchangeRate = CalculateExchangeRate(fiatAmount, cryptoAmount, fiatCurrency, cryptoCurrency);

                await _auditTrail.LogAsync("ValeFiatToCryptoConversionInitiated", new
                {
                    SourceBank = sourceBank,
                    FiatAmount = fiatAmount,
                    FiatCurrency = fiatCurrency,
                    CryptoAmount = cryptoAmount,
                    CryptoCurrency = cryptoCurrency,
                    Route = route,
                    ExchangeRate = exchangeRate,
                    Timestamp = DateTime.UtcNow
                });

                var conversionPayload = new
                {
                    sourceBank = sourceBank,
                    fiatAmount = fiatAmount,
                    fiatCurrency = fiatCurrency,
                    cryptoAmount = cryptoAmount,
                    cryptoCurrency = cryptoCurrency,
                    route = route,
                    mode = "PRODUCTION"
                };

                var jsonContent = JsonSerializer.Serialize(conversionPayload);
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_valeEndpoint}/api/conversion/fiat-to-crypto", content);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    if (result.ValueKind != JsonValueKind.Object ||
                        !result.TryGetProperty("transactionId", out var receipt) ||
                        receipt.ValueKind != JsonValueKind.String ||
                        string.IsNullOrWhiteSpace(receipt.GetString()) ||
                        (result.TryGetProperty("success", out var upstreamSuccess) &&
                         upstreamSuccess.ValueKind == JsonValueKind.False))
                    {
                        _logger.LogError("Vale upstream returned no authenticated transaction reference or refused the operation.");
                        return new ValeFiatToCryptoResult { Success = false, Error = "VALE_REFERENCE_UNVERIFIED" };
                    }
                    var verifiedReference = receipt.GetString()!;

                    var vaultId = result.TryGetProperty("vaultId", out var upstreamVault)
                        && upstreamVault.ValueKind == JsonValueKind.String ? upstreamVault.GetString() : null;
                    if (string.IsNullOrWhiteSpace(vaultId))
                    {
                        _logger.LogError("Vale upstream omitted vault identifier; refusing invented destination vault.");
                        return new ValeFiatToCryptoResult { Success = false, Error = "VALE_VAULT_UNVERIFIED" };
                    }

                    await _auditTrail.LogAsync("ValeFiatToCryptoConversionCompleted", new
                    {
                        SourceBank = sourceBank,
                        VaultId = vaultId,
                        Route = route,
                        ExchangeRate = exchangeRate,
                        Status = "success",
                        Timestamp = DateTime.UtcNow
                    });

                    return new ValeFiatToCryptoResult
                    {
                        Success = true,
                        VaultId = vaultId,
                        Route = route,
                        ExchangeRate = exchangeRate,
                        TransactionId = verifiedReference
                    };
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    _logger.LogError("Vale fiat-to-crypto conversion failed: {Error}", errorContent);
                    
                    return new ValeFiatToCryptoResult
                    {
                        Success = false,
                        Error = $"Conversion failed: {errorContent}"
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Vale fiat-to-crypto conversion error");
                throw;
            }
        }

        public async Task<ValeTransferStatus> GetTransferStatusAsync(string transferId)
        {
            try
            {
                _logger.LogInformation("Getting Vale transfer status: {TransferId}", transferId);

                var response = await _httpClient.GetAsync($"{_valeEndpoint}/api/transfer/status/{transferId}");

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    return new ValeTransferStatus
                    {
                        TransferId = transferId,
                        Status = result.GetProperty("status").GetString() ?? "unknown",
                        Route = result.GetProperty("route").GetString() ?? "unknown",
                        Timestamp = DateTime.UtcNow
                    };
                }
                else
                {
                    return new ValeTransferStatus
                    {
                        TransferId = transferId,
                        Status = "error",
                        Route = "unknown",
                        Timestamp = DateTime.UtcNow
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get Vale transfer status");
                return new ValeTransferStatus
                {
                    TransferId = transferId,
                    Status = "error",
                    Route = "unknown",
                    Timestamp = DateTime.UtcNow
                };
            }
        }

        private string DetermineOptimalRoute(double amount, string currency)
        {
            if (amount >= 100000)
            {
                return "Citibank → JP Morgan → Bank of China (Payout)";
            }
            else if (amount >= 10000)
            {
                return "Capitec → Bank of China (Payout)";
            }
            else
            {
                return "Direct → Bank of China (Payout)";
            }
        }

        private string DetermineConversionRoute(string sourceBank, string fiatCurrency, string cryptoCurrency)
        {
            var sourceBankLower = sourceBank.ToLower();
            
            if (_bankEndpoints.ContainsKey(sourceBankLower))
            {
                return $"{sourceBank} → Vale Liquidity Bridge → Bank of China (Crypto Payout)";
            }
            else
            {
                return $"{sourceBank} → Multi-Bank Pool → Bank of China (Crypto Payout)";
            }
        }

        private decimal CalculateExchangeRate(decimal fiatAmount, double cryptoAmount, string fiatCurrency, string cryptoCurrency)
        {
            if (cryptoAmount == 0) return 0;
            return fiatAmount / (decimal)cryptoAmount;
        }
    }

    public class ValeBridgeResult
    {
        public bool Success { get; set; }
        public string Route { get; set; } = string.Empty;
        public string LiquidityProvider { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class ValeFiatToCryptoResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string Route { get; set; } = string.Empty;
        public decimal ExchangeRate { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class ValeTransferStatus
    {
        public string TransferId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Route { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }
}
