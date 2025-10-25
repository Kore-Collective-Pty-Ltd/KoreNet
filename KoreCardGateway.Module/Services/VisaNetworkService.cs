using KoreCardGateway.Module.Configuration;
using KoreCardGateway.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Newtonsoft.Json;
using System.Net.Http.Headers;
using System.Text;

namespace KoreCardGateway.Module.Services;

public class VisaNetworkService : ICardNetworkService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<VisaNetworkService> _logger;
    private readonly CardNetworkOptions _options;

    public string NetworkName => "Visa";

    public VisaNetworkService(
        HttpClient httpClient,
        ILogger<VisaNetworkService> logger,
        IOptions<CardNetworkOptions> options)
    {
        _httpClient = httpClient;
        _logger = logger;
        _options = options.Value.Visa;

        _httpClient.BaseAddress = new Uri(_options.BaseUrl);
        _httpClient.DefaultRequestHeaders.Add("X-API-Key", _options.ApiKey);
        _httpClient.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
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
            _logger.LogInformation("Processing Visa authorization for transaction {TransactionId}", request.TransactionId);

            var visaRequest = new
            {
                transactionId = request.TransactionId,
                merchantId = request.MerchantId,
                amount = request.Amount,
                currency = request.Currency,
                card = new
                {
                    number = request.CardNumber,
                    expiryDate = request.ExpiryDate,
                    cvv = request.CVV
                },
                metadata = request.Metadata
            };

            var content = new StringContent(JsonConvert.SerializeObject(visaRequest), Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync("/v1/authorize", content, cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var visaResponse = JsonConvert.DeserializeObject<dynamic>(responseContent);

                return new CardNetworkResponse
                {
                    Success = true,
                    TransactionId = request.TransactionId,
                    AuthorizationCode = visaResponse?.authorizationCode ?? string.Empty,
                    NetworkTransactionId = visaResponse?.networkTransactionId ?? string.Empty,
                    Status = "AUTHORIZED",
                    Message = "Transaction authorized successfully",
                    ProcessedAmount = request.Amount,
                    ProcessedAt = DateTime.UtcNow
                };
            }

            _logger.LogWarning("Visa authorization failed for transaction {TransactionId}: {StatusCode}", 
                request.TransactionId, response.StatusCode);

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
            _logger.LogError(ex, "Error processing Visa authorization for transaction {TransactionId}", request.TransactionId);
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
            _logger.LogInformation("Processing Visa capture for transaction {TransactionId}", request.TransactionId);

            var visaRequest = new
            {
                transactionId = request.TransactionId,
                amount = request.Amount,
                currency = request.Currency
            };

            var content = new StringContent(JsonConvert.SerializeObject(visaRequest), Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync("/v1/capture", content, cancellationToken);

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
            _logger.LogError(ex, "Error processing Visa capture for transaction {TransactionId}", request.TransactionId);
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
            _logger.LogInformation("Processing Visa refund for transaction {TransactionId}", request.TransactionId);

            var visaRequest = new
            {
                transactionId = request.TransactionId,
                amount = request.Amount,
                currency = request.Currency,
                reason = request.Metadata.GetValueOrDefault("reason", "Customer request")
            };

            var content = new StringContent(JsonConvert.SerializeObject(visaRequest), Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync("/v1/refund", content, cancellationToken);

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
            _logger.LogError(ex, "Error processing Visa refund for transaction {TransactionId}", request.TransactionId);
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
            _logger.LogInformation("Processing Visa void for transaction {TransactionId}", request.TransactionId);

            var response = await _httpClient.PostAsync($"/v1/void/{request.TransactionId}", null, cancellationToken);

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
            _logger.LogError(ex, "Error processing Visa void for transaction {TransactionId}", request.TransactionId);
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
            _logger.LogInformation("Validating Visa card");

            var validationRequest = new
            {
                cardNumber = request.CardNumber,
                expiryDate = request.ExpiryDate,
                cvv = request.CVV
            };

            var content = new StringContent(JsonConvert.SerializeObject(validationRequest), Encoding.UTF8, "application/json");
            var response = await _httpClient.PostAsync("/v1/validate", content, cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var visaResponse = JsonConvert.DeserializeObject<dynamic>(responseContent);

                return new CardValidationResponse
                {
                    IsValid = visaResponse?.isValid ?? false,
                    CardType = "Visa",
                    IssuerBank = visaResponse?.issuerBank ?? string.Empty,
                    IssuerCountry = visaResponse?.issuerCountry ?? string.Empty
                };
            }

            return new CardValidationResponse
            {
                IsValid = false,
                ValidationErrors = new List<string> { "Card validation failed" }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating Visa card");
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
            var response = await _httpClient.GetAsync("/health", cancellationToken);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Visa health check failed");
            return false;
        }
    }
}
