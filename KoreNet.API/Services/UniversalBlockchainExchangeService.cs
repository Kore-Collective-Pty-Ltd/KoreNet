using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace KoreNet.API.Services
{
    public interface IUniversalBlockchainExchangeService
    {
        Task<ExchangeTransferResult> ExecuteTransferAsync(string exchangeName, ExchangeTransferRequest request);
        Task<ExchangeBalanceResult> GetBalanceAsync(string exchangeName, string currency);
        Task<ExchangeHealthResult> CheckExchangeHealthAsync(string exchangeName);
    }

    public class UniversalBlockchainExchangeService : IUniversalBlockchainExchangeService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly ILogger<UniversalBlockchainExchangeService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;

        private readonly Dictionary<string, string> _supportedExchanges = new()
        {
            { "Ovex", "BlockchainExchanges:Ovex" },
            { "SpectroCoin", "BlockchainExchanges:SpectroCoin" },
            { "Luno", "BlockchainExchanges:Luno" },
            { "Valr", "BlockchainExchanges:Valr" },
            { "IceCubed", "BlockchainExchanges:IceCubed" }
        };

        public UniversalBlockchainExchangeService(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILogger<UniversalBlockchainExchangeService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner)
        {
            _httpClient = httpClientFactory.CreateClient();
            _configuration = configuration;
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
        }

        public async Task<ExchangeTransferResult> ExecuteTransferAsync(string exchangeName, ExchangeTransferRequest request)
        {
            var operationId = Guid.NewGuid().ToString();
            
            try
            {
                if (!_supportedExchanges.ContainsKey(exchangeName))
                {
                    throw new ArgumentException($"Unsupported exchange: {exchangeName}");
                }

                var configPath = _supportedExchanges[exchangeName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var apiSecret = _configuration[$"{configPath}:ApiSecret"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    throw new InvalidOperationException($"{exchangeName} integration is disabled");
                }

                _logger.LogInformation("Executing {ExchangeName} transfer: {Amount} {Currency} to {Destination}",
                    exchangeName, request.Amount, request.Currency, request.DestinationAddress);

                var transferPayload = new
                {
                    currency = request.Currency,
                    amount = request.Amount,
                    destination_address = request.DestinationAddress,
                    network = request.Network,
                    operation_id = operationId,
                    initiated_by = "KORENET_UNIVERSAL_LICK",
                    timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };

                var jsonPayload = JsonSerializer.Serialize(transferPayload);
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var signature = _lickSigner.GenerateSignature(jsonPayload, timestamp);
                var traceId = Guid.NewGuid().ToString();

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{baseUrl}/v1/withdrawals");
                httpRequest.Headers.Add("x-lick-ts", timestamp);
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("X-API-KEY", apiKey);
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                await _auditTrail.LogAsync($"{exchangeName}_transfer_executed", new
                {
                    exchange = exchangeName,
                    operation_id = operationId,
                    amount = request.Amount,
                    currency = request.Currency,
                    destination = request.DestinationAddress,
                    network = request.Network,
                    status_code = response.StatusCode,
                    lick_authenticated = true
                });

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var transactionHash = result.TryGetProperty("transaction_hash", out var txHash) 
                        ? txHash.GetString() 
                        : result.TryGetProperty("txid", out var txId) 
                            ? txId.GetString() 
                            : operationId;

                    _logger.LogInformation("{ExchangeName} transfer successful: {TransactionHash}", exchangeName, transactionHash);

                    return new ExchangeTransferResult
                    {
                        Success = true,
                        ExchangeName = exchangeName,
                        TransactionHash = transactionHash,
                        OperationId = operationId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Network = request.Network,
                        Message = $"Transfer completed successfully via {exchangeName}",
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
                else
                {
                    _logger.LogError("{ExchangeName} transfer failed: {StatusCode} - {Response}", 
                        exchangeName, response.StatusCode, responseContent);

                    return new ExchangeTransferResult
                    {
                        Success = false,
                        ExchangeName = exchangeName,
                        OperationId = operationId,
                        Message = $"{exchangeName} transfer failed: {response.StatusCode}",
                        Error = responseContent,
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing {ExchangeName} transfer: {OperationId}", exchangeName, operationId);

                await _auditTrail.LogAsync($"{exchangeName}_transfer_error", new
                {
                    exchange = exchangeName,
                    operation_id = operationId,
                    error = ex.Message,
                    stack_trace = ex.StackTrace
                });

                return new ExchangeTransferResult
                {
                    Success = false,
                    ExchangeName = exchangeName,
                    OperationId = operationId,
                    Message = $"{exchangeName} transfer failed",
                    Error = ex.Message,
                    LickAuthenticated = false
                };
            }
        }

        public async Task<ExchangeBalanceResult> GetBalanceAsync(string exchangeName, string currency)
        {
            try
            {
                if (!_supportedExchanges.ContainsKey(exchangeName))
                {
                    throw new ArgumentException($"Unsupported exchange: {exchangeName}");
                }

                var configPath = _supportedExchanges[exchangeName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    throw new InvalidOperationException($"{exchangeName} integration is disabled");
                }

                _logger.LogInformation("Fetching {Currency} balance from {ExchangeName}", currency, exchangeName);

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var payload = JsonSerializer.Serialize(new { currency = currency });
                var signature = _lickSigner.GenerateSignature(payload, timestamp);
                var traceId = Guid.NewGuid().ToString();

                var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{baseUrl}/v1/balances/{currency}");
                httpRequest.Headers.Add("x-lick-ts", timestamp);
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("X-API-KEY", apiKey);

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
                        ExchangeName = exchangeName,
                        Currency = currency,
                        Balance = balance,
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
                else
                {
                    _logger.LogError("{ExchangeName} balance fetch failed: {StatusCode}", exchangeName, response.StatusCode);

                    return new ExchangeBalanceResult
                    {
                        Success = false,
                        ExchangeName = exchangeName,
                        Currency = currency,
                        Error = $"Balance fetch failed: {response.StatusCode}",
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching {ExchangeName} balance for {Currency}", exchangeName, currency);

                return new ExchangeBalanceResult
                {
                    Success = false,
                    ExchangeName = exchangeName,
                    Currency = currency,
                    Error = ex.Message,
                    LickAuthenticated = false
                };
            }
        }

        public async Task<ExchangeHealthResult> CheckExchangeHealthAsync(string exchangeName)
        {
            try
            {
                if (!_supportedExchanges.ContainsKey(exchangeName))
                {
                    throw new ArgumentException($"Unsupported exchange: {exchangeName}");
                }

                var configPath = _supportedExchanges[exchangeName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    return new ExchangeHealthResult
                    {
                        ExchangeName = exchangeName,
                        IsHealthy = false,
                        Message = $"{exchangeName} integration is disabled",
                        Enabled = false
                    };
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var payload = JsonSerializer.Serialize(new { health_check = true });
                var signature = _lickSigner.GenerateSignature(payload, timestamp);
                var traceId = Guid.NewGuid().ToString();

                var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{baseUrl}/health");
                httpRequest.Headers.Add("x-lick-ts", timestamp);
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("X-API-KEY", apiKey);

                var response = await _httpClient.SendAsync(httpRequest);

                return new ExchangeHealthResult
                {
                    ExchangeName = exchangeName,
                    IsHealthy = response.IsSuccessStatusCode,
                    StatusCode = (int)response.StatusCode,
                    Message = response.IsSuccessStatusCode 
                        ? $"{exchangeName} is healthy" 
                        : $"{exchangeName} health check failed",
                    Enabled = enabled,
                    LickAuthenticated = true,
                    TraceId = traceId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking {ExchangeName} health", exchangeName);

                return new ExchangeHealthResult
                {
                    ExchangeName = exchangeName,
                    IsHealthy = false,
                    Message = $"Health check error: {ex.Message}",
                    Enabled = false,
                    LickAuthenticated = false
                };
            }
        }
    }

    public class ExchangeTransferRequest
    {
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
    }

    public class ExchangeTransferResult
    {
        public bool Success { get; set; }
        public string ExchangeName { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    public class ExchangeBalanceResult
    {
        public bool Success { get; set; }
        public string ExchangeName { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Error { get; set; } = string.Empty;
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    public class ExchangeHealthResult
    {
        public string ExchangeName { get; set; } = string.Empty;
        public bool IsHealthy { get; set; }
        public int StatusCode { get; set; }
        public string Message { get; set; } = string.Empty;
        public bool Enabled { get; set; }
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }
}
