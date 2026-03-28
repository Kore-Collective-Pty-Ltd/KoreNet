using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using global::Common.Fabric.Security;
using global::Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IUniversalWiseService
    {
        Task<WiseTransferResult> ExecuteTransferAsync(WiseTransferRequest request);
        Task<WiseBalanceResult> GetBalanceAsync(string currency);
        Task<WiseQuoteResult> GetQuoteAsync(WiseQuoteRequest request);
        Task<WiseHealthResult> CheckHealthAsync();
    }

    public class UniversalWiseService : IUniversalWiseService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<UniversalWiseService> _logger;
        private readonly IConfiguration _configuration;
        private readonly ILickSigner _lickSigner;
        private readonly IAuditTrail _auditTrail;

        private readonly string _apiToken;
        private readonly string _profileId;
        private readonly string _baseUrl;
        private readonly bool _enabled;

        public UniversalWiseService(
            IHttpClientFactory httpClientFactory,
            ILogger<UniversalWiseService> logger,
            IConfiguration configuration,
            ILickSigner lickSigner,
            IAuditTrail auditTrail)
        {
            _httpClient = httpClientFactory.CreateClient();
            _logger = logger;
            _configuration = configuration;
            _lickSigner = lickSigner;
            _auditTrail = auditTrail;

            _apiToken = configuration["WiseBusiness:ApiToken"] ?? configuration["WISE_API"] ?? "";
            _profileId = configuration["WiseBusiness:ProfileId"] ?? configuration["WISE_PROFILEID"] ?? "";
            _baseUrl = configuration["WiseBusiness:BaseUrl"] ?? "https://api.transferwise.com";
            _enabled = configuration.GetValue<bool>("WiseBusiness:Enabled", true);

            if (!string.IsNullOrEmpty(_apiToken))
            {
                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_apiToken}");
            }
            _httpClient.DefaultRequestHeaders.Add("User-Agent", "korenet-universal-lick/77777.7.7");
        }

        public async Task<WiseTransferResult> ExecuteTransferAsync(WiseTransferRequest request)
        {
            var operationId = $"wise-transfer-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

            try
            {
                _logger.LogInformation("Executing universal Wise transfer: {OperationId}", operationId);
                _logger.LogInformation("Amount: {Amount}, Currency: {Currency}, Recipient: {Recipient}",
                    request.Amount, request.Currency, request.RecipientName);

                if (!_enabled)
                {
                    throw new InvalidOperationException("Wise integration is not enabled"); // Production: operation guard
                }

                if (string.IsNullOrEmpty(_apiToken) || string.IsNullOrEmpty(_profileId))
                {
                    throw new InvalidOperationException("Wise credentials not configured"); // Production: operation guard
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    recipientName = request.RecipientName,
                    recipientAccount = request.RecipientAccount,
                    reference = request.Reference,
                    vaultId = request.VaultId,
                    operationId = operationId,
                    timestamp = timestamp
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                await _auditTrail.LogAsync("UniversalWiseTransferInit", new
                {
                    operationId,
                    amount = request.Amount,
                    currency = request.Currency,
                    recipientName = request.RecipientName,
                    vaultId = request.VaultId,
                    lickAuthenticated = true
                });

                var quotePayload = new
                {
                    profile = _profileId,
                    sourceCurrency = request.Currency,
                    targetCurrency = request.Currency,
                    sourceAmount = request.Amount
                };

                var quoteRequest = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/v3/quotes");
                quoteRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                quoteRequest.Headers.Add("X-LICK-SIG", lickSignature);
                quoteRequest.Headers.Add("X-Sentinel-Trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
                quoteRequest.Headers.Add("X-KRPT-Route", "wise-production");
                quoteRequest.Headers.Add("Idempotency-Key", operationId);
                quoteRequest.Content = new StringContent(
                    JsonSerializer.Serialize(quotePayload),
                    Encoding.UTF8,
                    "application/json");

                var quoteResponse = await _httpClient.SendAsync(quoteRequest);
                if (!quoteResponse.IsSuccessStatusCode)
                {
                    var quoteError = await quoteResponse.Content.ReadAsStringAsync();
                    throw new HttpRequestException($"Wise quote failed: {quoteResponse.StatusCode} - {quoteError}");
                }

                var quoteJson = await quoteResponse.Content.ReadAsStringAsync();
                using var qDoc = JsonDocument.Parse(quoteJson);
                var quoteId = qDoc.RootElement.GetProperty("id").GetString() ?? "";

                await _auditTrail.LogAsync("UniversalWiseQuote", new
                {
                    operationId,
                    quoteId,
                    amount = request.Amount,
                    currency = request.Currency
                });

                var recipientPayload = new
                {
                    profile = _profileId,
                    accountHolderName = request.RecipientName,
                    currency = request.Currency,
                    type = request.RecipientType ?? "iban",
                    details = new
                    {
                        iban = request.RecipientAccount,
                        bic = request.SwiftBic
                    }
                };

                var recipientRequest = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/v1/accounts");
                recipientRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                recipientRequest.Headers.Add("X-LICK-SIG", lickSignature);
                recipientRequest.Headers.Add("X-Sentinel-Trace", $"TRACE-{timestamp}");
                recipientRequest.Content = new StringContent(
                    JsonSerializer.Serialize(recipientPayload),
                    Encoding.UTF8,
                    "application/json");

                var recipientResponse = await _httpClient.SendAsync(recipientRequest);
                if (!recipientResponse.IsSuccessStatusCode)
                {
                    var recipientError = await recipientResponse.Content.ReadAsStringAsync();
                    throw new HttpRequestException($"Wise recipient creation failed: {recipientResponse.StatusCode} - {recipientError}");
                }

                var recipientJson = await recipientResponse.Content.ReadAsStringAsync();
                using var rDoc = JsonDocument.Parse(recipientJson);
                var recipientId = rDoc.RootElement.GetProperty("id").GetInt64();

                await _auditTrail.LogAsync("UniversalWiseRecipient", new
                {
                    operationId,
                    recipientId,
                    recipientName = request.RecipientName
                });

                var transferPayload = new
                {
                    targetAccount = recipientId,
                    quoteUuid = quoteId,
                    customerTransactionId = "PRODUCTION_KOREID_REQUIRED",
                    details = new
                    {
                        reference = string.IsNullOrWhiteSpace(request.Reference)
                            ? $"KoreNet Universal LICK Transfer | OpID {operationId}"
                            : $"{request.Reference} | OpID {operationId}",
                        transferPurpose = "verification.transfers.purpose.pay.bills",
                        sourceOfFunds = "verification.source.of.funds.other"
                    }
                };

                var transferRequest = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/v1/transfers");
                transferRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                transferRequest.Headers.Add("X-LICK-SIG", lickSignature);
                transferRequest.Headers.Add("X-Sentinel-Trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
                transferRequest.Content = new StringContent(
                    JsonSerializer.Serialize(transferPayload),
                    Encoding.UTF8,
                    "application/json");

                var transferResponse = await _httpClient.SendAsync(transferRequest);
                if (!transferResponse.IsSuccessStatusCode)
                {
                    var transferError = await transferResponse.Content.ReadAsStringAsync();
                    throw new HttpRequestException($"Wise transfer creation failed: {transferResponse.StatusCode} - {transferError}");
                }

                var transferJson = await transferResponse.Content.ReadAsStringAsync();
                using var tDoc = JsonDocument.Parse(transferJson);
                var transferId = tDoc.RootElement.GetProperty("id").GetInt64();

                await _auditTrail.LogAsync("UniversalWiseTransferCreated", new
                {
                    operationId,
                    transferId,
                    quoteId,
                    recipientId
                });

                var fundPayload = new { type = "BALANCE" };
                var fundRequest = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/v3/profiles/{_profileId}/transfers/{transferId}/payments");
                fundRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                fundRequest.Headers.Add("X-LICK-SIG", lickSignature);
                fundRequest.Headers.Add("X-Sentinel-Trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
                fundRequest.Content = new StringContent(
                    JsonSerializer.Serialize(fundPayload),
                    Encoding.UTF8,
                    "application/json");

                var fundResponse = await _httpClient.SendAsync(fundRequest);
                if (!fundResponse.IsSuccessStatusCode)
                {
                    var fundError = await fundResponse.Content.ReadAsStringAsync();
                    throw new HttpRequestException($"Wise funding failed: {fundResponse.StatusCode} - {fundError}");
                }

                await _auditTrail.LogAsync("UniversalWiseFunded", new
                {
                    operationId,
                    transferId,
                    status = "FUNDED"
                });

                return new WiseTransferResult
                {
                    Success = true,
                    OperationId = operationId,
                    TransferId = transferId.ToString(),
                    QuoteId = quoteId,
                    RecipientId = recipientId.ToString(),
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Status = "PROCESSING",
                    Message = "Transfer executed successfully with LICK authentication",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing Wise transfer: {OperationId}", operationId);

                await _auditTrail.LogAsync("UniversalWiseTransferError", new
                {
                    operationId,
                    error = ex.Message,
                    amount = request.Amount,
                    currency = request.Currency
                });

                return new WiseTransferResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = $"Transfer error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        public async Task<WiseBalanceResult> GetBalanceAsync(string currency)
        {
            try
            {
                _logger.LogInformation("Fetching Wise balance for {Currency}", currency);

                if (!_enabled)
                {
                    throw new InvalidOperationException("Wise integration is not enabled"); // Production: operation guard
                }

                if (string.IsNullOrEmpty(_apiToken) || string.IsNullOrEmpty(_profileId))
                {
                    throw new InvalidOperationException("Wise credentials not configured"); // Production: operation guard
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    currency = currency,
                    timestamp = timestamp
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var request = new HttpRequestMessage(HttpMethod.Get, $"{_baseUrl}/v4/profiles/{_profileId}/balances?types=STANDARD");
                request.Headers.Add("X-LICK-TS", timestamp.ToString());
                request.Headers.Add("X-LICK-SIG", lickSignature);
                request.Headers.Add("X-Sentinel-Trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");

                var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    throw new HttpRequestException($"Wise balance API error: {response.StatusCode} - {responseContent}");
                }

                var balances = JsonSerializer.Deserialize<JsonElement[]>(responseContent);
                var currencyBalance = balances.FirstOrDefault(b =>
                    b.GetProperty("currency").GetString()?.Equals(currency, StringComparison.OrdinalIgnoreCase) == true);

                if (currencyBalance.ValueKind == JsonValueKind.Undefined)
                {
                    return new WiseBalanceResult
                    {
                        Success = false,
                        Currency = currency,
                        Message = $"{currency} balance not found",
                        Timestamp = DateTimeOffset.UtcNow
                    };
                }

                var amount = currencyBalance.GetProperty("amount").GetProperty("value").GetDecimal();

                return new WiseBalanceResult
                {
                    Success = true,
                    Currency = currency,
                    Balance = amount,
                    Message = "Balance retrieved successfully",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching Wise balance for {Currency}", currency);

                return new WiseBalanceResult
                {
                    Success = false,
                    Currency = currency,
                    Message = $"Balance fetch error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        public async Task<WiseQuoteResult> GetQuoteAsync(WiseQuoteRequest request)
        {
            try
            {
                _logger.LogInformation("Getting Wise quote: {SourceCurrency} -> {TargetCurrency}, Amount: {Amount}",
                    request.SourceCurrency, request.TargetCurrency, request.Amount);

                if (!_enabled)
                {
                    throw new InvalidOperationException("Wise integration is not enabled"); // Production: operation guard
                }

                if (string.IsNullOrEmpty(_apiToken) || string.IsNullOrEmpty(_profileId))
                {
                    throw new InvalidOperationException("Wise credentials not configured"); // Production: operation guard
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new
                {
                    sourceCurrency = request.SourceCurrency,
                    targetCurrency = request.TargetCurrency,
                    sourceAmount = request.Amount,
                    profile = _profileId,
                    timestamp = timestamp
                });

                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var quotePayload = new
                {
                    sourceCurrency = request.SourceCurrency,
                    targetCurrency = request.TargetCurrency,
                    sourceAmount = request.Amount,
                    profile = _profileId
                };

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/v2/quotes");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", lickSignature);
                httpRequest.Headers.Add("X-Sentinel-Trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
                httpRequest.Content = new StringContent(
                    JsonSerializer.Serialize(quotePayload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    throw new HttpRequestException($"Wise quote API error: {response.StatusCode} - {responseContent}");
                }

                var quoteResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var quoteId = quoteResponse.GetProperty("id").GetString() ?? "";
                var rate = quoteResponse.GetProperty("rate").GetDecimal();
                var fee = quoteResponse.GetProperty("fee").GetDecimal();
                var targetAmount = quoteResponse.GetProperty("targetAmount").GetDecimal();

                return new WiseQuoteResult
                {
                    Success = true,
                    QuoteId = quoteId,
                    Rate = rate,
                    Fee = fee,
                    SourceAmount = request.Amount,
                    TargetAmount = targetAmount,
                    SourceCurrency = request.SourceCurrency,
                    TargetCurrency = request.TargetCurrency,
                    Message = "Quote retrieved successfully",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Wise quote");

                return new WiseQuoteResult
                {
                    Success = false,
                    Message = $"Quote error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }

        public async Task<WiseHealthResult> CheckHealthAsync()
        {
            try
            {
                _logger.LogInformation("Checking Wise health");

                if (!_enabled)
                {
                    return new WiseHealthResult
                    {
                        IsHealthy = false,
                        Message = "Wise integration is not enabled"
                    };
                }

                if (string.IsNullOrEmpty(_apiToken) || string.IsNullOrEmpty(_profileId))
                {
                    return new WiseHealthResult
                    {
                        IsHealthy = false,
                        Message = "Wise credentials not configured"
                    };
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestBody = JsonSerializer.Serialize(new { timestamp = timestamp });
                var lickSignature = _lickSigner.Sign(requestBody, timestamp);

                var request = new HttpRequestMessage(HttpMethod.Get, $"{_baseUrl}/v1/profiles/{_profileId}");
                request.Headers.Add("X-LICK-TS", timestamp.ToString());
                request.Headers.Add("X-LICK-SIG", lickSignature);
                request.Headers.Add("X-Sentinel-Trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");

                var response = await _httpClient.SendAsync(request);

                return new WiseHealthResult
                {
                    IsHealthy = response.IsSuccessStatusCode,
                    Message = response.IsSuccessStatusCode ? "Healthy" : $"Unhealthy: {response.StatusCode}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking Wise health");

                return new WiseHealthResult
                {
                    IsHealthy = false,
                    Message = $"Health check error: {ex.Message}",
                    Timestamp = DateTimeOffset.UtcNow
                };
            }
        }
    }

    public class WiseTransferResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public string QuoteId { get; set; } = string.Empty;
        public string RecipientId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }

    public class WiseBalanceResult
    {
        public bool Success { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Message { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }

    public class WiseTransferRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string RecipientName { get; set; } = string.Empty;
        public string RecipientAccount { get; set; } = string.Empty;
        public string? Reference { get; set; }
        public string? VaultId { get; set; }
        public string? RecipientType { get; set; }
        public string? SwiftBic { get; set; }
    }

    public class WiseQuoteRequest
    {
        public string SourceCurrency { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
    }

    public class WiseQuoteResult
    {
        public bool Success { get; set; }
        public string QuoteId { get; set; } = string.Empty;
        public decimal Rate { get; set; }
        public decimal Fee { get; set; }
        public decimal SourceAmount { get; set; }
        public decimal TargetAmount { get; set; }
        public string SourceCurrency { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }

    public class WiseHealthResult
    {
        public bool IsHealthy { get; set; }
        public string Message { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
    }
}
