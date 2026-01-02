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
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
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
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(jsonPayload, ts);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{baseUrl}/v1/withdrawals");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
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

                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new { currency = currency });
                var signature = _lickSigner.Sign(payload, ts);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{baseUrl}/v1/balances/{currency}");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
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

                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new { health_check = true });
                var signature = _lickSigner.Sign(payload, ts);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{baseUrl}/health");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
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
}
