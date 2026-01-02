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
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IUniversalSouthAfricanBankService
    {
        Task<BankTransferResult> ExecuteTransferAsync(string bankName, BankTransferRequest request);
        Task<BankBalanceResult> GetBalanceAsync(string bankName, string accountId);
        Task<BankHealthResult> CheckBankHealthAsync(string bankName);
    }

    public class UniversalSouthAfricanBankService : IUniversalSouthAfricanBankService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly ILogger<UniversalSouthAfricanBankService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;

        private readonly Dictionary<string, string> _supportedBanks = new()
        {
            { "Absa", "SouthAfricanBanks:Absa" },
            { "FNB", "SouthAfricanBanks:FNB" },
            { "Nedbank", "SouthAfricanBanks:Nedbank" },
            { "Capitec", "SouthAfricanBanks:Capitec" },
            { "StandardBank", "SouthAfricanBanks:StandardBank" },
            { "Ithala", "SouthAfricanBanks:Ithala" },
            { "AfricanBank", "SouthAfricanBanks:AfricanBank" },
            { "Tymebank", "SouthAfricanBanks:Tymebank" },
            { "Investec", "SouthAfricanBanks:Investec" }
        };

        public UniversalSouthAfricanBankService(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILogger<UniversalSouthAfricanBankService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner)
        {
            _httpClient = httpClientFactory.CreateClient();
            _configuration = configuration;
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
        }

        public async Task<BankTransferResult> ExecuteTransferAsync(string bankName, BankTransferRequest request)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            try
            {
                if (!_supportedBanks.ContainsKey(bankName))
                {
                    throw new ArgumentException($"Unsupported bank: {bankName}");
                }

                var configPath = _supportedBanks[bankName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var apiSecret = _configuration[$"{configPath}:ApiSecret"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    throw new InvalidOperationException($"{bankName} integration is disabled");
                }

                _logger.LogInformation("Executing transfer via {BankName}: {Amount} {Currency} from {Source} to {Destination}",
                    bankName, request.Amount, request.Currency, request.SourceAccount, request.DestinationAccount);

                var transferPayload = new
                {
                    source_account = request.SourceAccount,
                    destination_account = request.DestinationAccount,
                    amount = request.Amount,
                    currency = request.Currency,
                    reference = request.Reference,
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

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{baseUrl}/v1/transfers");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("Authorization", $"Bearer {apiKey}");
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                await _auditTrail.LogAsync($"{bankName}_transfer_executed", new
                {
                    bank = bankName,
                    operation_id = operationId,
                    amount = request.Amount,
                    currency = request.Currency,
                    source = request.SourceAccount,
                    destination = request.DestinationAccount,
                    status_code = response.StatusCode,
                    lick_authenticated = true
                });

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var transactionId = result.TryGetProperty("transaction_id", out var txId) 
                        ? txId.GetString() 
                        : operationId;

                    _logger.LogInformation("{BankName} transfer successful: {TransactionId}", bankName, transactionId);

                    return new BankTransferResult
                    {
                        Success = true,
                        BankName = bankName,
                        TransactionId = transactionId,
                        OperationId = operationId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Message = $"Transfer completed successfully via {bankName}",
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
                else
                {
                    _logger.LogError("{BankName} transfer failed: {StatusCode} - {Response}", 
                        bankName, response.StatusCode, responseContent);

                    return new BankTransferResult
                    {
                        Success = false,
                        BankName = bankName,
                        OperationId = operationId,
                        Message = $"{bankName} transfer failed: {response.StatusCode}",
                        Error = responseContent,
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing {BankName} transfer: {OperationId}", bankName, operationId);

                await _auditTrail.LogAsync($"{bankName}_transfer_error", new
                {
                    bank = bankName,
                    operation_id = operationId,
                    error = ex.Message,
                    stack_trace = ex.StackTrace
                });

                return new BankTransferResult
                {
                    Success = false,
                    BankName = bankName,
                    OperationId = operationId,
                    Message = $"{bankName} transfer failed",
                    Error = ex.Message,
                    LickAuthenticated = false
                };
            }
        }

        public async Task<BankBalanceResult> GetBalanceAsync(string bankName, string accountId)
        {
            try
            {
                if (!_supportedBanks.ContainsKey(bankName))
                {
                    throw new ArgumentException($"Unsupported bank: {bankName}");
                }

                var configPath = _supportedBanks[bankName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    throw new InvalidOperationException($"{bankName} integration is disabled");
                }

                _logger.LogInformation("Fetching balance from {BankName} for account {AccountId}", bankName, accountId);

                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new { account_id = accountId });
                var signature = _lickSigner.Sign(payload, ts);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{baseUrl}/v1/accounts/{accountId}/balance");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("Authorization", $"Bearer {apiKey}");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var balance = result.TryGetProperty("balance", out var bal) 
                        ? bal.GetDecimal() 
                        : 0m;
                    var currency = result.TryGetProperty("currency", out var curr) 
                        ? curr.GetString() 
                        : "ZAR";

                    return new BankBalanceResult
                    {
                        Success = true,
                        BankName = bankName,
                        AccountId = accountId,
                        Balance = balance,
                        Currency = currency,
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
                else
                {
                    _logger.LogError("{BankName} balance fetch failed: {StatusCode}", bankName, response.StatusCode);

                    return new BankBalanceResult
                    {
                        Success = false,
                        BankName = bankName,
                        AccountId = accountId,
                        Error = $"Balance fetch failed: {response.StatusCode}",
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching {BankName} balance for account {AccountId}", bankName, accountId);

                return new BankBalanceResult
                {
                    Success = false,
                    BankName = bankName,
                    AccountId = accountId,
                    Error = ex.Message,
                    LickAuthenticated = false
                };
            }
        }

        public async Task<BankHealthResult> CheckBankHealthAsync(string bankName)
        {
            try
            {
                if (!_supportedBanks.ContainsKey(bankName))
                {
                    throw new ArgumentException($"Unsupported bank: {bankName}");
                }

                var configPath = _supportedBanks[bankName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    return new BankHealthResult
                    {
                        BankName = bankName,
                        IsHealthy = false,
                        Message = $"{bankName} integration is disabled",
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
                httpRequest.Headers.Add("Authorization", $"Bearer {apiKey}");

                var response = await _httpClient.SendAsync(httpRequest);

                return new BankHealthResult
                {
                    BankName = bankName,
                    IsHealthy = response.IsSuccessStatusCode,
                    StatusCode = (int)response.StatusCode,
                    Message = response.IsSuccessStatusCode 
                        ? $"{bankName} is healthy" 
                        : $"{bankName} health check failed",
                    Enabled = enabled,
                    LickAuthenticated = true,
                    TraceId = traceId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking {BankName} health", bankName);

                return new BankHealthResult
                {
                    BankName = bankName,
                    IsHealthy = false,
                    Message = $"Health check error: {ex.Message}",
                    Enabled = false,
                    LickAuthenticated = false
                };
            }
        }
    }

    public class BankTransferRequest
    {
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
    }


    public class BankBalanceResult
    {
        public bool Success { get; set; }
        public string BankName { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Error { get; set; } = string.Empty;
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    public class BankHealthResult
    {
        public string BankName { get; set; } = string.Empty;
        public bool IsHealthy { get; set; }
        public int StatusCode { get; set; }
        public string Message { get; set; } = string.Empty;
        public bool Enabled { get; set; }
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }
}
