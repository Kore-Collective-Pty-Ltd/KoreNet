using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IUniversalCryptoExchangeService
    {
        Task<ExchangeTransferResult> ExecuteTransferAsync(ExchangeTransferRequest request);
        Task<ExchangeBalanceResult> GetBalanceAsync(string exchange, string currency);
        Task<ExchangeHealthResult> CheckExchangeHealthAsync(string exchange);
    }

    public class UniversalCryptoExchangeService : IUniversalCryptoExchangeService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<UniversalCryptoExchangeService> _logger;
        private readonly IConfiguration _configuration;
        private readonly ILickSigner _lickSigner;

        private readonly Dictionary<string, ExchangeConfig> _exchangeConfigs;

        public UniversalCryptoExchangeService(
            IHttpClientFactory httpClientFactory,
            ILogger<UniversalCryptoExchangeService> logger,
            IConfiguration configuration,
            ILickSigner lickSigner)
        {
            _httpClient = httpClientFactory.CreateClient();
            _logger = logger;
            _configuration = configuration;
            _lickSigner = lickSigner;

            _exchangeConfigs = new Dictionary<string, ExchangeConfig>
            {
                ["coinbase"] = new ExchangeConfig
                {
                    Name = "Coinbase",
                    BaseUrl = configuration["CryptoExchanges:Coinbase:BaseUrl"] ?? "https://api.coinbase.com",
                    ApiKey = configuration["CryptoExchanges:Coinbase:ApiKey"] ?? "",
                    ApiSecret = configuration["CryptoExchanges:Coinbase:ApiSecret"] ?? "",
                    Enabled = configuration.GetValue<bool>("CryptoExchanges:Coinbase:Enabled", true)
                },
                ["kraken"] = new ExchangeConfig
                {
                    Name = "Kraken",
                    BaseUrl = configuration["CryptoExchanges:Kraken:BaseUrl"] ?? "https://api.kraken.com",
                    ApiKey = configuration["CryptoExchanges:Kraken:ApiKey"] ?? "",
                    ApiSecret = configuration["CryptoExchanges:Kraken:ApiSecret"] ?? "",
                    Enabled = configuration.GetValue<bool>("CryptoExchanges:Kraken:Enabled", true)
                },
                ["binance"] = new ExchangeConfig
                {
                    Name = "Binance",
                    BaseUrl = configuration["CryptoExchanges:Binance:BaseUrl"] ?? "https://api.binance.com",
                    ApiKey = configuration["CryptoExchanges:Binance:ApiKey"] ?? "",
                    ApiSecret = configuration["CryptoExchanges:Binance:ApiSecret"] ?? "",
                    Enabled = configuration.GetValue<bool>("CryptoExchanges:Binance:Enabled", true)
                }
            };
        }

        public async Task<ExchangeTransferResult> ExecuteTransferAsync(ExchangeTransferRequest request)
        {
            var operationId = $"{request.Exchange.ToLower()}-transfer-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

            try
            {
                _logger.LogInformation("Executing universal crypto exchange transfer: {OperationId}", operationId);
                _logger.LogInformation("Exchange: {Exchange}, Currency: {Currency}, Amount: {Amount}, Destination: {Destination}",
                    request.Exchange, request.Currency, request.Amount, request.DestinationAddress);

                if (!_exchangeConfigs.TryGetValue(request.Exchange.ToLower(), out var config))
                {
                    throw new ArgumentException($"Unsupported exchange: {request.Exchange}");
                }

                if (!config.Enabled)
                {
                    throw new InvalidOperationException($"Exchange {config.Name} is not enabled");
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    exchange = request.Exchange,
                    currency = request.Currency,
                    amount = request.Amount,
                    destinationAddress = request.DestinationAddress,
                    vaultId = request.VaultId,
                    operationId = operationId,
                    timestamp = timestamp
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{config.BaseUrl}/v1/withdraw");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", lickSignature);
                httpRequest.Headers.Add("X-Sentinel-Trace"PRODUCTION_KOREID_REQUIRED"
                httpRequest.Headers.Add("X-KRPT-Route", $"{request.Exchange}-production");
                httpRequest.Headers.Add("Idempotency-Key"PRODUCTION_KOREID_REQUIRED"

                if (!string.IsNullOrEmpty(config.ApiKey))
                {
                    httpRequest.Headers.Add("X-API-Key", config.ApiKey);
                }

                httpRequest.Content = new StringContent(requestBody, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                _logger.LogInformation("Exchange API response: {StatusCode} - {Content}",
                    response.StatusCode, responseContent);

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var txHash = result.TryGetProperty("transactionHash", out var hash)
                        ? hash.GetString()
                        : result.TryGetProperty("txid", out var txid)
                            ? txid.GetString()
                            : null;
                    
                    var withdrawalId = result.TryGetProperty("id", out var idProp) ? idProp.GetString() :
                                      result.TryGetProperty("withdrawal_id", out var wdId) ? wdId.GetString() : operationId;
                    var transferStatus = result.TryGetProperty("status", out var statusProp) ? statusProp.GetString() : "pending";

                    if (string.IsNullOrEmpty(txHash))
                    {
                        var terminalStatuses = new[] { "completed", "confirmed", "success", "failed", "cancelled", "rejected" };
                        var pendingStatuses = new[] { "pending", "processing", "submitted", "awaiting_approval" };
                        
                        for (var pollAttempt = 0; pollAttempt < 10; pollAttempt++)
                        {
                            await Task.Delay(3000);
                            
                            var statusRequest = new HttpRequestMessage(HttpMethod.Get, $"{config.BaseUrl}/v1/withdrawal/{withdrawalId}");
                            statusRequest.Headers.Add("X-LICK-TS", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString());
                            statusRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign(withdrawalId, DateTimeOffset.UtcNow.ToUnixTimeSeconds()));
                            if (!string.IsNullOrEmpty(config.ApiKey))
                                statusRequest.Headers.Add("X-API-Key", config.ApiKey);
                            
                            var statusResponse = await _httpClient.SendAsync(statusRequest);
                            if (!statusResponse.IsSuccessStatusCode)
                            {
                                _logger.LogWarning("Exchange withdrawal status check failed: {StatusCode}", statusResponse.StatusCode);
                                continue;
                            }
                            
                            var statusContent = await statusResponse.Content.ReadAsStringAsync();
                            var statusResult = JsonSerializer.Deserialize<JsonElement>(statusContent);
                            
                            txHash = statusResult.TryGetProperty("transactionHash", out var pollHash) ? pollHash.GetString() :
                                    statusResult.TryGetProperty("txid", out var pollTxid) ? pollTxid.GetString() : null;
                            transferStatus = statusResult.TryGetProperty("status", out var pollStatus) ? pollStatus.GetString() : transferStatus;
                            
                            if (!string.IsNullOrEmpty(txHash))
                                break;
                            
                            if (terminalStatuses.Contains(transferStatus?.ToLowerInvariant()))
                                break;
                            
                            if (!pendingStatuses.Contains(transferStatus?.ToLowerInvariant()))
                                break;
                        }
                    }

                    var hasRealTxHash = !string.IsNullOrEmpty(txHash) && !txHash.Contains("-pending");
                    var isConfirmed = transferStatus?.Equals("completed", StringComparison.OrdinalIgnoreCase) == true ||
                                     transferStatus?.Equals("confirmed", StringComparison.OrdinalIgnoreCase) == true ||
                                     transferStatus?.Equals("success", StringComparison.OrdinalIgnoreCase) == true;

                    if (!hasRealTxHash && !isConfirmed)
                    {
                        _logger.LogWarning("Exchange transfer stuck - no blockchain confirmation: {OperationId}, Status: {Status}", operationId, transferStatus);
                        return new ExchangeTransferResult
                        {
                            Success = false,
                            OperationId = operationId,
                            Exchange = config.Name,
                            TransactionHash = withdrawalId,
                            Amount = request.Amount,
                            Currency = request.Currency,
                            Message = $"Transfer initiated but not confirmed on blockchain. Status: {transferStatus}",
                            Error = $"Transfer stuck in status: {transferStatus}. WithdrawalId: {withdrawalId}",
                            Timestamp = DateTimeOffset.UtcNow
                        };
                    }

                    return new ExchangeTransferResult
                    {
                        Success = true,
                        OperationId = operationId,
                        Exchange = config.Name,
                        TransactionHash = txHash ?? withdrawalId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Message = $"Transfer executed and confirmed on {config.Name}",
                        Timestamp = DateTimeOffset.UtcNow
                    };
                }

                _logger.LogWarning("Exchange transfer failed: {StatusCode} - {Content}",
                    response.StatusCode, responseContent);

                return new ExchangeTransferResult
                {
                    Success = false,
                    OperationId = operationId,
                    Exchange = config.Name,
                    Message = $"Transfer failed: {response.StatusCode} - {responseContent}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing exchange transfer: {OperationId}", operationId);

                return new ExchangeTransferResult
                {
                    Success = false,
                    OperationId = operationId,
                    Exchange = request.Exchange,
                    Message = $"Transfer error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        public async Task<ExchangeBalanceResult> GetBalanceAsync(string exchange, string currency)
        {
            try
            {
                _logger.LogInformation("Fetching balance for {Exchange} - {Currency}", exchange, currency);

                if (!_exchangeConfigs.TryGetValue(exchange.ToLower(), out var config))
                {
                    throw new ArgumentException($"Unsupported exchange: {exchange}");
                }

                if (!config.Enabled)
                {
                    throw new InvalidOperationException($"Exchange {config.Name} is not enabled");
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    exchange = exchange,
                    currency = currency,
                    timestamp = timestamp
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{config.BaseUrl}/v1/balance/{currency}");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", lickSignature);
                httpRequest.Headers.Add("X-Sentinel-Trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");

                if (!string.IsNullOrEmpty(config.ApiKey))
                {
                    httpRequest.Headers.Add("X-API-Key", config.ApiKey);
                }

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var balance = result.TryGetProperty("balance", out var bal)
                        ? bal.GetDecimal()
                        : result.TryGetProperty("available", out var avail)
                            ? avail.GetDecimal()
                            : 0m;

                    return new ExchangeBalanceResult
                    {
                        Success = true,
                        Exchange = config.Name,
                        Currency = currency,
                        Balance = balance,
                        Timestamp = DateTimeOffset.UtcNow
                    };
                }

                return new ExchangeBalanceResult
                {
                    Success = false,
                    Exchange = config.Name,
                    Currency = currency,
                    Message = $"Failed to fetch balance: {response.StatusCode}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching balance for {Exchange} - {Currency}", exchange, currency);

                return new ExchangeBalanceResult
                {
                    Success = false,
                    Exchange = exchange,
                    Currency = currency,
                    Message = $"Balance fetch error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        public async Task<ExchangeHealthResult> CheckExchangeHealthAsync(string exchange)
        {
            try
            {
                _logger.LogInformation("Checking health for {Exchange}", exchange);

                if (!_exchangeConfigs.TryGetValue(exchange.ToLower(), out var config))
                {
                    return new ExchangeHealthResult
                    {
                        Exchange = exchange,
                        IsHealthy = false,
                        Message = $"Unsupported exchange: {exchange}"
                    };
                }

                if (!config.Enabled)
                {
                    return new ExchangeHealthResult
                    {
                        Exchange = config.Name,
                        IsHealthy = false,
                        Message = $"Exchange {config.Name} is not enabled"
                    };
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    exchange = exchange,
                    timestamp = timestamp
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{config.BaseUrl}/v1/health");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", lickSignature);
                httpRequest.Headers.Add("X-Sentinel-Trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");

                var response = await _httpClient.SendAsync(httpRequest);

                return new ExchangeHealthResult
                {
                    Exchange = config.Name,
                    IsHealthy = response.IsSuccessStatusCode,
                    Message = response.IsSuccessStatusCode ? "Healthy" : $"Unhealthy: {response.StatusCode}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking health for {Exchange}", exchange);

                return new ExchangeHealthResult
                {
                    Exchange = exchange,
                    IsHealthy = false,
                    Message = $"Health check error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        private class ExchangeConfig
        {
            public string Name { get; set; } = string.Empty;
            public string BaseUrl { get; set; } = string.Empty;
            public string ApiKey { get; set; } = string.Empty;
            public string ApiSecret { get; set; } = string.Empty;
            public bool Enabled { get; set; }
        }
    }

    public class ExchangeTransferRequest
    {
        public string Exchange { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
    }

    public class ExchangeTransferResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public string Exchange { get; set; } = string.Empty;
        public string ExchangeName { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }

    public class ExchangeBalanceResult
    {
        public bool Success { get; set; }
        public string Exchange { get; set; } = string.Empty;
        public string ExchangeName { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }

    public class ExchangeHealthResult
    {
        public string Exchange { get; set; } = string.Empty;
        public string ExchangeName { get; set; } = string.Empty;
        public bool IsHealthy { get; set; }
        public int StatusCode { get; set; }
        public string Message { get; set; } = string.Empty;
        public bool Enabled { get; set; }
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }
}
