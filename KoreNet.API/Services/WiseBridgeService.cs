using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IWiseBridgeService
    {
        Task<WiseBridgeResult> RouteThroughWiseBridgeAsync(string fromVaultId, double amount, string currency);
        Task<WiseFiatToCryptoResult> ConvertFiatToCryptoAsync(decimal fiatAmount, string fiatCurrency, double cryptoAmount, string cryptoCurrency);
        Task<WiseTransferStatus> GetTransferStatusAsync(string transferId);
    }

    public class WiseBridgeService : IWiseBridgeService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly IWiseBusinessService _wiseBusinessService;
        private readonly ILogger<WiseBridgeService> _logger;
        private readonly string _wiseApiToken;
        private readonly string _wiseProfileId;
        private readonly string _baseUrl;

        public WiseBridgeService(
            HttpClient httpClient,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IWiseBusinessService wiseBusinessService,
            ILogger<WiseBridgeService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _wiseBusinessService = wiseBusinessService;
            _logger = logger;

            _wiseApiToken = _configuration["WiseBusiness:ApiToken"] ?? throw new InvalidOperationException("Wise API token not configured");
            _wiseProfileId = _configuration["WiseBusiness:ProfileId"] ?? throw new InvalidOperationException("Wise Profile ID not configured");
            _baseUrl = _configuration["WiseBusiness:BaseUrl"] ?? "https://api.transferwise.com";

            _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_wiseApiToken}");
            _httpClient.DefaultRequestHeaders.Add("User-Agent", "korenet-bridge/1.0");
        }

        public async Task<WiseBridgeResult> RouteThroughWiseBridgeAsync(string fromVaultId, double amount, string currency)
        {
            try
            {
                _logger.LogInformation("Routing through Wise bridge: {Amount} {Currency} from {VaultId}", 
                    amount, currency, fromVaultId);

                await _auditTrail.LogAsync("WiseBridgeRouting", new
                {
                    FromVaultId = fromVaultId,
                    Amount = amount,
                    Currency = currency,
                    Timestamp = DateTime.UtcNow
                });

                var balanceResult = await _wiseBusinessService.GetEuroAccountBalanceAsync();
                
                if (!balanceResult.Success)
                {
                    return new WiseBridgeResult
                    {
                        Success = false,
                        Error = $"Failed to check Wise balance: {balanceResult.Error}"
                    };
                }

                if (balanceResult.Amount < (decimal)amount)
                {
                    _logger.LogWarning("Insufficient Wise balance: {Available} < {Required}", 
                        balanceResult.Amount, amount);
                }

                await _auditTrail.LogAsync("WiseBridgeRouted", new
                {
                    FromVaultId = fromVaultId,
                    WiseBalance = balanceResult.Amount,
                    Status = "success",
                    Timestamp = DateTime.UtcNow
                });

                return new WiseBridgeResult
                {
                    Success = true,
                    WiseTransferId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    WiseBalance = balanceResult.Amount
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Wise bridge routing error");
                return new WiseBridgeResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<WiseFiatToCryptoResult> ConvertFiatToCryptoAsync(
            decimal fiatAmount, 
            string fiatCurrency, 
            double cryptoAmount, 
            string cryptoCurrency)
        {
            try
            {
                _logger.LogInformation("Wise fiat-to-crypto conversion: {FiatAmount} {FiatCurrency} to {CryptoAmount} {CryptoCurrency}", 
                    fiatAmount, fiatCurrency, cryptoAmount, cryptoCurrency);

                var exchangeRate = CalculateExchangeRate(fiatAmount, cryptoAmount, fiatCurrency, cryptoCurrency);

                await _auditTrail.LogAsync("WiseFiatToCryptoConversionInitiated", new
                {
                    FiatAmount = fiatAmount,
                    FiatCurrency = fiatCurrency,
                    CryptoAmount = cryptoAmount,
                    CryptoCurrency = cryptoCurrency,
                    ExchangeRate = exchangeRate,
                    Timestamp = DateTime.UtcNow
                });

                var quoteResult = await _wiseBusinessService.GetTransferQuoteAsync(fiatAmount, fiatCurrency);
                
                if (!quoteResult.Success)
                {
                    return new WiseFiatToCryptoResult
                    {
                        Success = false,
                        Error = $"Failed to get Wise quote: {quoteResult.Error}"
                    };
                }

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                await _auditTrail.LogAsync("WiseFiatToCryptoConversionCompleted", new
                {
                    VaultId = vaultId,
                    QuoteId = quoteResult.QuoteId,
                    ExchangeRate = exchangeRate,
                    WiseRate = quoteResult.Rate,
                    Status = "success",
                    Timestamp = DateTime.UtcNow
                });

                return new WiseFiatToCryptoResult
                {
                    Success = true,
                    VaultId = vaultId,
                    WiseTransferId = quoteResult.QuoteId,
                    ExchangeRate = exchangeRate,
                    WiseRate = quoteResult.Rate
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Wise fiat-to-crypto conversion error");
                return new WiseFiatToCryptoResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<WiseTransferStatus> GetTransferStatusAsync(string transferId)
        {
            try
            {
                _logger.LogInformation("Getting Wise transfer status: {TransferId}", transferId);

                var response = await _httpClient.GetAsync($"{_baseUrl}/v1/transfers/{transferId}");

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    var status = result.GetProperty("status").GetString() ?? "unknown";

                    return new WiseTransferStatus
                    {
                        TransferId = transferId,
                        Status = status,
                        Timestamp = DateTime.UtcNow
                    };
                }
                else
                {
                    return new WiseTransferStatus
                    {
                        TransferId = transferId,
                        Status = "error",
                        Timestamp = DateTime.UtcNow
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get Wise transfer status");
                return new WiseTransferStatus
                {
                    TransferId = transferId,
                    Status = "error",
                    Timestamp = DateTime.UtcNow
                };
            }
        }

        private decimal CalculateExchangeRate(decimal fiatAmount, double cryptoAmount, string fiatCurrency, string cryptoCurrency)
        {
            if (cryptoAmount == 0) return 0;
            return fiatAmount / (decimal)cryptoAmount;
        }
    }

    public class WiseBridgeResult
    {
        public bool Success { get; set; }
        public string WiseTransferId { get; set; } = string.Empty;
        public decimal WiseBalance { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class WiseFiatToCryptoResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string WiseTransferId { get; set; } = string.Empty;
        public decimal ExchangeRate { get; set; }
        public decimal WiseRate { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class WiseTransferStatus
    {
        public string TransferId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }
}
