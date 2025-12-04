using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IUniversalCardNetworkService
    {
        Task<CardNetworkTransactionResult> ProcessTransactionAsync(CardNetworkTransactionRequest request);
        Task<CardNetworkAuthResult> AuthorizeTransactionAsync(CardNetworkAuthRequest request);
        Task<CardNetworkSettlementResult> SettleTransactionAsync(CardNetworkSettlementRequest request);
        Task<CardNetworkHealthResult> CheckNetworkHealthAsync(string network);
    }

    public class UniversalCardNetworkService : IUniversalCardNetworkService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<UniversalCardNetworkService> _logger;
        private readonly IConfiguration _configuration;
        private readonly ILickSigner _lickSigner;

        private readonly Dictionary<string, CardNetworkConfig> _networkConfigs;

        public UniversalCardNetworkService(
            IHttpClientFactory httpClientFactory,
            ILogger<UniversalCardNetworkService> logger,
            IConfiguration configuration,
            ILickSigner lickSigner)
        {
            _httpClient = httpClientFactory.CreateClient();
            _logger = logger;
            _configuration = configuration;
            _lickSigner = lickSigner;

            _networkConfigs = new Dictionary<string, CardNetworkConfig>
            {
                ["visa"] = new CardNetworkConfig
                {
                    Name = "Visa",
                    BaseUrl = configuration["CardNetworks:Visa:BaseUrl"] ?? "https://api.visa.com",
                    ApiKey = configuration["CardNetworks:Visa:ApiKey"] ?? "",
                    ApiSecret = configuration["CardNetworks:Visa:ApiSecret"] ?? "",
                    MerchantId = configuration["CardNetworks:Visa:MerchantId"] ?? "",
                    Enabled = configuration.GetValue<bool>("CardNetworks:Visa:Enabled", true)
                },
                ["mastercard"] = new CardNetworkConfig
                {
                    Name = "Mastercard",
                    BaseUrl = configuration["CardNetworks:Mastercard:BaseUrl"] ?? "https://api.mastercard.com",
                    ApiKey = configuration["CardNetworks:Mastercard:ApiKey"] ?? "",
                    ApiSecret = configuration["CardNetworks:Mastercard:ApiSecret"] ?? "",
                    MerchantId = configuration["CardNetworks:Mastercard:MerchantId"] ?? "",
                    Enabled = configuration.GetValue<bool>("CardNetworks:Mastercard:Enabled", true)
                },
                ["unionpay"] = new CardNetworkConfig
                {
                    Name = "UnionPay",
                    BaseUrl = configuration["CardNetworks:UnionPay:BaseUrl"] ?? "https://api.unionpay.com",
                    ApiKey = configuration["CardNetworks:UnionPay:ApiKey"] ?? "",
                    ApiSecret = configuration["CardNetworks:UnionPay:ApiSecret"] ?? "",
                    MerchantId = configuration["CardNetworks:UnionPay:MerchantId"] ?? "",
                    Enabled = configuration.GetValue<bool>("CardNetworks:UnionPay:Enabled", true)
                }
            };
        }

        public async Task<CardNetworkTransactionResult> ProcessTransactionAsync(CardNetworkTransactionRequest request)
        {
            var operationId = $"{request.Network.ToLower()}-txn-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

            try
            {
                _logger.LogInformation("Processing universal card network transaction: {OperationId}", operationId);
                _logger.LogInformation("Network: {Network}, Amount: {Amount}, Currency: {Currency}, Type: {Type}",
                    request.Network, request.Amount, request.Currency, request.TransactionType);

                if (!_networkConfigs.TryGetValue(request.Network.ToLower(), out var config))
                {
                    throw new ArgumentException($"Unsupported card network: {request.Network}");
                }

                if (!config.Enabled)
                {
                    throw new InvalidOperationException($"Card network {config.Name} is not enabled");
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    network = request.Network,
                    transactionType = request.TransactionType,
                    amount = request.Amount,
                    currency = request.Currency,
                    merchantId = config.MerchantId,
                    cardToken = request.CardToken,
                    vaultId = request.VaultId,
                    operationId = operationId,
                    timestamp = timestamp,
                    metadata = request.Metadata
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{config.BaseUrl}/v1/transactions");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", lickSignature);
                httpRequest.Headers.Add("X-Sentinel-Trace", Guid.NewGuid().ToString());
                httpRequest.Headers.Add("X-KRPT-Route", $"{request.Network}-production");
                httpRequest.Headers.Add("Idempotency-Key", Guid.NewGuid().ToString());

                if (!string.IsNullOrEmpty(config.ApiKey))
                {
                    httpRequest.Headers.Add("X-API-Key", config.ApiKey);
                }

                httpRequest.Content = new StringContent(requestBody, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                _logger.LogInformation("Card network API response: {StatusCode} - {Content}",
                    response.StatusCode, responseContent);

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var transactionId = result.TryGetProperty("transactionId", out var txId)
                        ? txId.GetString()
                        : result.TryGetProperty("id", out var id)
                            ? id.GetString()
                            : operationId;

                    var authCode = result.TryGetProperty("authorizationCode", out var auth)
                        ? auth.GetString()
                        : result.TryGetProperty("authCode", out var code)
                            ? code.GetString()
                            : "";

                    return new CardNetworkTransactionResult
                    {
                        Success = true,
                        OperationId = operationId,
                        Network = config.Name,
                        TransactionId = transactionId,
                        AuthorizationCode = authCode,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Status = "APPROVED",
                        Message = $"Transaction processed successfully on {config.Name}",
                        Timestamp = DateTimeOffset.UtcNow
                    };
                }

                _logger.LogWarning("Card network transaction failed: {StatusCode} - {Content}",
                    response.StatusCode, responseContent);

                return new CardNetworkTransactionResult
                {
                    Success = false,
                    OperationId = operationId,
                    Network = config.Name,
                    Status = "DECLINED",
                    Message = $"Transaction failed: {response.StatusCode} - {responseContent}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing card network transaction: {OperationId}", operationId);

                return new CardNetworkTransactionResult
                {
                    Success = false,
                    OperationId = operationId,
                    Network = request.Network,
                    Status = "ERROR",
                    Message = $"Transaction error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        public async Task<CardNetworkAuthResult> AuthorizeTransactionAsync(CardNetworkAuthRequest request)
        {
            var operationId = $"{request.Network.ToLower()}-auth-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

            try
            {
                _logger.LogInformation("Authorizing card network transaction: {OperationId}", operationId);

                if (!_networkConfigs.TryGetValue(request.Network.ToLower(), out var config))
                {
                    throw new ArgumentException($"Unsupported card network: {request.Network}");
                }

                if (!config.Enabled)
                {
                    throw new InvalidOperationException($"Card network {config.Name} is not enabled");
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    network = request.Network,
                    amount = request.Amount,
                    currency = request.Currency,
                    merchantId = config.MerchantId,
                    cardToken = request.CardToken,
                    operationId = operationId,
                    timestamp = timestamp
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{config.BaseUrl}/v1/authorize");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", lickSignature);
                httpRequest.Headers.Add("X-Sentinel-Trace", Guid.NewGuid().ToString());

                if (!string.IsNullOrEmpty(config.ApiKey))
                {
                    httpRequest.Headers.Add("X-API-Key", config.ApiKey);
                }

                httpRequest.Content = new StringContent(requestBody, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var authCode = result.TryGetProperty("authorizationCode", out var auth)
                        ? auth.GetString()
                        : "";

                    return new CardNetworkAuthResult
                    {
                        Success = true,
                        OperationId = operationId,
                        Network = config.Name,
                        AuthorizationCode = authCode,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Message = "Authorization successful",
                        Timestamp = DateTimeOffset.UtcNow
                    };
                }

                return new CardNetworkAuthResult
                {
                    Success = false,
                    OperationId = operationId,
                    Network = config.Name,
                    Message = $"Authorization failed: {response.StatusCode}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error authorizing card network transaction: {OperationId}", operationId);

                return new CardNetworkAuthResult
                {
                    Success = false,
                    OperationId = operationId,
                    Network = request.Network,
                    Message = $"Authorization error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        public async Task<CardNetworkSettlementResult> SettleTransactionAsync(CardNetworkSettlementRequest request)
        {
            var operationId = $"{request.Network.ToLower()}-settle-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

            try
            {
                _logger.LogInformation("Settling card network transaction: {OperationId}", operationId);

                if (!_networkConfigs.TryGetValue(request.Network.ToLower(), out var config))
                {
                    throw new ArgumentException($"Unsupported card network: {request.Network}");
                }

                if (!config.Enabled)
                {
                    throw new InvalidOperationException($"Card network {config.Name} is not enabled");
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    network = request.Network,
                    transactionId = request.TransactionId,
                    authorizationCode = request.AuthorizationCode,
                    amount = request.Amount,
                    currency = request.Currency,
                    operationId = operationId,
                    timestamp = timestamp
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{config.BaseUrl}/v1/settle");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", lickSignature);
                httpRequest.Headers.Add("X-Sentinel-Trace", Guid.NewGuid().ToString());

                if (!string.IsNullOrEmpty(config.ApiKey))
                {
                    httpRequest.Headers.Add("X-API-Key", config.ApiKey);
                }

                httpRequest.Content = new StringContent(requestBody, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    return new CardNetworkSettlementResult
                    {
                        Success = true,
                        OperationId = operationId,
                        Network = config.Name,
                        TransactionId = request.TransactionId,
                        SettlementId = $"{operationId}-settled",
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Message = "Settlement successful",
                        Timestamp = DateTimeOffset.UtcNow
                    };
                }

                return new CardNetworkSettlementResult
                {
                    Success = false,
                    OperationId = operationId,
                    Network = config.Name,
                    TransactionId = request.TransactionId,
                    Message = $"Settlement failed: {response.StatusCode}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error settling card network transaction: {OperationId}", operationId);

                return new CardNetworkSettlementResult
                {
                    Success = false,
                    OperationId = operationId,
                    Network = request.Network,
                    TransactionId = request.TransactionId,
                    Message = $"Settlement error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        public async Task<CardNetworkHealthResult> CheckNetworkHealthAsync(string network)
        {
            try
            {
                _logger.LogInformation("Checking health for {Network}", network);

                if (!_networkConfigs.TryGetValue(network.ToLower(), out var config))
                {
                    return new CardNetworkHealthResult
                    {
                        Network = network,
                        IsHealthy = false,
                        Message = $"Unsupported card network: {network}"
                    };
                }

                if (!config.Enabled)
                {
                    return new CardNetworkHealthResult
                    {
                        Network = config.Name,
                        IsHealthy = false,
                        Message = $"Card network {config.Name} is not enabled"
                    };
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    network = network,
                    timestamp = timestamp
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{config.BaseUrl}/v1/health");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", lickSignature);
                httpRequest.Headers.Add("X-Sentinel-Trace", Guid.NewGuid().ToString());

                var response = await _httpClient.SendAsync(httpRequest);

                return new CardNetworkHealthResult
                {
                    Network = config.Name,
                    IsHealthy = response.IsSuccessStatusCode,
                    Message = response.IsSuccessStatusCode ? "Healthy" : $"Unhealthy: {response.StatusCode}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking health for {Network}", network);

                return new CardNetworkHealthResult
                {
                    Network = network,
                    IsHealthy = false,
                    Message = $"Health check error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        private class CardNetworkConfig
        {
            public string Name { get; set; } = string.Empty;
            public string BaseUrl { get; set; } = string.Empty;
            public string ApiKey { get; set; } = string.Empty;
            public string ApiSecret { get; set; } = string.Empty;
            public string MerchantId { get; set; } = string.Empty;
            public bool Enabled { get; set; }
        }
    }

    public class CardNetworkTransactionRequest
    {
        public string Network { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string CardToken { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CardNetworkTransactionResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string AuthorizationCode { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }

    public class CardNetworkAuthRequest
    {
        public string Network { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string CardToken { get; set; } = string.Empty;
    }

    public class CardNetworkAuthResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string AuthorizationCode { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }

    public class CardNetworkSettlementRequest
    {
        public string Network { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string AuthorizationCode { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class CardNetworkSettlementResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }

    public class CardNetworkHealthResult
    {
        public string Network { get; set; } = string.Empty;
        public bool IsHealthy { get; set; }
        public string Message { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }
}
