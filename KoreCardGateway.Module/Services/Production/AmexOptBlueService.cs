using KoreCardGateway.Module.Configuration;
using KoreCardGateway.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Newtonsoft.Json;
using Polly;
using Polly.CircuitBreaker;
using Polly.Retry;
using System.Net.Http.Headers;
using System.Text;

namespace KoreCardGateway.Module.Services.Production;

public class AmexOptBlueService : ICardNetworkService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<AmexOptBlueService> _logger;
    private readonly CardNetworkOptions _options;
    private readonly AsyncRetryPolicy<HttpResponseMessage> _retryPolicy;
    private readonly AsyncCircuitBreakerPolicy<HttpResponseMessage> _circuitBreakerPolicy;

    public string NetworkName => "Amex";

    public AmexOptBlueService(
        HttpClient httpClient,
        ILogger<AmexOptBlueService> logger,
        IOptions<CardNetworkOptions> options)
    {
        _httpClient = httpClient;
        _logger = logger;
        _options = options.Value.Amex;

        _httpClient.BaseAddress = new Uri(_options.BaseUrl);
        _httpClient.DefaultRequestHeaders.Add("X-AMEX-API-KEY", _options.ApiKey);
        _httpClient.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        _retryPolicy = Policy
            .HandleResult<HttpResponseMessage>(r => !r.IsSuccessStatusCode && (int)r.StatusCode >= 500)
            .Or<HttpRequestException>()
            .WaitAndRetryAsync(
                retryCount: 3,
                sleepDurationProvider: retryAttempt => TimeSpan.FromSeconds(Math.Pow(2, retryAttempt)),
                onRetry: (outcome, timespan, retryCount, context) =>
                {
                    _logger.LogWarning("Amex API retry {RetryCount} after {Delay}ms", retryCount, timespan.TotalMilliseconds);
                });

        _circuitBreakerPolicy = Policy
            .HandleResult<HttpResponseMessage>(r => !r.IsSuccessStatusCode)
            .Or<HttpRequestException>()
            .CircuitBreakerAsync(
                handledEventsAllowedBeforeBreaking: 5,
                durationOfBreak: TimeSpan.FromMinutes(1),
                onBreak: (outcome, duration) =>
                {
                    _logger.LogError("Amex API circuit breaker opened for {Duration}s", duration.TotalSeconds);
                },
                onReset: () =>
                {
                    _logger.LogInformation("Amex API circuit breaker reset");
                });
    }

    public async Task<CardNetworkResponse> ProcessTransactionAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        return request.Type switch
        {
            TransactionType.Authorization => await AuthorizeAsync(request, cancellationToken),
            TransactionType.Capture => await CaptureAsync(request, cancellationToken),
            TransactionType.Refund => await RefundAsync(request, cancellationToken),
            TransactionType.Void => await VoidAsync(request, cancellationToken),
            _ => throw new ArgumentException($"Unsupported transaction type: {request.Type}")
        };
    }

    public async Task<CardNetworkResponse> AuthorizeAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Processing Amex OptBlue authorization for transaction {TransactionId}", request.TransactionId);

            var amexRequest = new
            {
                merchant_id = _options.MerchantId,
                terminal_id = _options.TerminalId,
                transaction_id = request.TransactionId,
                card_number = request.CardNumber,
                expiry_date = request.ExpiryDate,
                cvv = request.CVV,
                amount = request.Amount,
                currency = request.Currency,
                merchant_name = request.Metadata.GetValueOrDefault("merchantName", "KoreCard"),
                merchant_category_code = request.Metadata.GetValueOrDefault("mcc", "6012"),
                transaction_date = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                transaction_time = DateTime.UtcNow.ToString("HH:mm:ss"),
                enhanced_data = new
                {
                    customer_reference = request.Metadata.GetValueOrDefault("customerRef", string.Empty),
                    invoice_number = request.Metadata.GetValueOrDefault("invoiceNumber", string.Empty),
                    order_number = request.Metadata.GetValueOrDefault("orderNumber", string.Empty)
                }
            };

            var content = new StringContent(JsonConvert.SerializeObject(amexRequest), Encoding.UTF8, "application/json");
            var response = await _retryPolicy.ExecuteAsync(async () =>
                await _circuitBreakerPolicy.ExecuteAsync(async () =>
                    await _httpClient.PostAsync("/optblue/v1/authorize", content, cancellationToken)));

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var amexResponse = JsonConvert.DeserializeObject<AmexOptBlueResponse>(responseContent);

                return new CardNetworkResponse
                {
                    Success = amexResponse?.ResponseCode == "00",
                    TransactionId = request.TransactionId,
                    AuthorizationCode = amexResponse?.AuthorizationCode ?? string.Empty,
                    NetworkTransactionId = amexResponse?.NetworkReferenceId ?? string.Empty,
                    Status = amexResponse?.ResponseCode == "00" ? "AUTHORIZED" : "DECLINED",
                    Message = amexResponse?.ResponseMessage ?? "Transaction processed",
                    ProcessedAmount = request.Amount,
                    ProcessedAt = DateTime.UtcNow
                };
            }

            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "DECLINED",
                Message = $"Authorization failed: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Amex authorization for transaction {TransactionId}", request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public async Task<CardNetworkResponse> CaptureAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Processing Amex capture for transaction {TransactionId}", request.TransactionId);

            var amexRequest = new
            {
                merchant_id = _options.MerchantId,
                terminal_id = _options.TerminalId,
                transaction_id = request.TransactionId,
                authorization_code = request.Metadata.GetValueOrDefault("authorizationCode", string.Empty),
                amount = request.Amount,
                currency = request.Currency
            };

            var content = new StringContent(JsonConvert.SerializeObject(amexRequest), Encoding.UTF8, "application/json");
            var response = await _retryPolicy.ExecuteAsync(async () =>
                await _circuitBreakerPolicy.ExecuteAsync(async () =>
                    await _httpClient.PostAsync("/optblue/v1/capture", content, cancellationToken)));

            if (response.IsSuccessStatusCode)
            {
                return new CardNetworkResponse
                {
                    Success = true,
                    TransactionId = request.TransactionId,
                    Status = "CAPTURED",
                    Message = "Transaction captured successfully",
                    ProcessedAmount = request.Amount,
                    ProcessedAt = DateTime.UtcNow
                };
            }

            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "FAILED",
                Message = $"Capture failed: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Amex capture for transaction {TransactionId}", request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public async Task<CardNetworkResponse> RefundAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Processing Amex refund for transaction {TransactionId}", request.TransactionId);

            var amexRequest = new
            {
                merchant_id = _options.MerchantId,
                terminal_id = _options.TerminalId,
                transaction_id = request.TransactionId,
                original_transaction_id = request.Metadata.GetValueOrDefault("originalTransactionId", request.TransactionId),
                amount = request.Amount,
                currency = request.Currency,
                reason = request.Metadata.GetValueOrDefault("reason", "Customer request")
            };

            var content = new StringContent(JsonConvert.SerializeObject(amexRequest), Encoding.UTF8, "application/json");
            var response = await _retryPolicy.ExecuteAsync(async () =>
                await _circuitBreakerPolicy.ExecuteAsync(async () =>
                    await _httpClient.PostAsync("/optblue/v1/refund", content, cancellationToken)));

            if (response.IsSuccessStatusCode)
            {
                return new CardNetworkResponse
                {
                    Success = true,
                    TransactionId = request.TransactionId,
                    Status = "REFUNDED",
                    Message = "Transaction refunded successfully",
                    ProcessedAmount = request.Amount,
                    ProcessedAt = DateTime.UtcNow
                };
            }

            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "FAILED",
                Message = $"Refund failed: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Amex refund for transaction {TransactionId}", request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public async Task<CardNetworkResponse> VoidAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Processing Amex void for transaction {TransactionId}", request.TransactionId);

            var amexRequest = new
            {
                merchant_id = _options.MerchantId,
                terminal_id = _options.TerminalId,
                transaction_id = request.TransactionId,
                authorization_code = request.Metadata.GetValueOrDefault("authorizationCode", string.Empty)
            };

            var content = new StringContent(JsonConvert.SerializeObject(amexRequest), Encoding.UTF8, "application/json");
            var response = await _retryPolicy.ExecuteAsync(async () =>
                await _circuitBreakerPolicy.ExecuteAsync(async () =>
                    await _httpClient.PostAsync("/optblue/v1/void", content, cancellationToken)));

            if (response.IsSuccessStatusCode)
            {
                return new CardNetworkResponse
                {
                    Success = true,
                    TransactionId = request.TransactionId,
                    Status = "VOIDED",
                    Message = "Transaction voided successfully",
                    ProcessedAt = DateTime.UtcNow
                };
            }

            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "FAILED",
                Message = $"Void failed: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Amex void for transaction {TransactionId}", request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public async Task<CardValidationResponse> ValidateCardAsync(CardValidationRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            if (!request.CardNumber.StartsWith("34") && !request.CardNumber.StartsWith("37"))
            {
                return new CardValidationResponse
                {
                    IsValid = false,
                    ValidationErrors = new List<string> { "Not an American Express card" }
                };
            }

            if (request.CardNumber.Length != 15)
            {
                return new CardValidationResponse
                {
                    IsValid = false,
                    ValidationErrors = new List<string> { "Invalid Amex card number length" }
                };
            }

            return new CardValidationResponse
            {
                IsValid = true,
                CardType = "Amex",
                IssuerBank = "American Express",
                IssuerCountry = "USA"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating Amex card");
            return new CardValidationResponse
            {
                IsValid = false,
                ValidationErrors = new List<string> { ex.Message }
            };
        }
    }

    public async Task<bool> CheckHealthAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var response = await _httpClient.GetAsync("/optblue/v1/health", cancellationToken);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Amex health check failed");
            return false;
        }
    }
}

public class AmexOptBlueResponse
{
    [JsonProperty("response_code")]
    public string? ResponseCode { get; set; }

    [JsonProperty("response_message")]
    public string? ResponseMessage { get; set; }

    [JsonProperty("authorization_code")]
    public string? AuthorizationCode { get; set; }

    [JsonProperty("network_reference_id")]
    public string? NetworkReferenceId { get; set; }
}
