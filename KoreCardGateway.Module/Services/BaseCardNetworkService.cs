using KoreCardGateway.Module.Configuration;
using KoreCardGateway.Module.Models;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json;
using System.Net.Http.Headers;
using System.Text;

namespace KoreCardGateway.Module.Services;

public abstract class BaseCardNetworkService : ICardNetworkService
{
    protected readonly HttpClient HttpClient;
    protected readonly ILogger Logger;
    protected readonly NetworkConfig Options;

    public abstract string NetworkName { get; }

    protected BaseCardNetworkService(
        HttpClient httpClient,
        ILogger logger,
        NetworkConfig options)
    {
        HttpClient = httpClient;
        Logger = logger;
        Options = options;

        HttpClient.BaseAddress = new Uri(options.BaseUrl);
        HttpClient.DefaultRequestHeaders.Add("X-API-Key", options.ApiKey);
        HttpClient.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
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

    public virtual async Task<CardNetworkResponse> AuthorizeAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            Logger.LogInformation("Processing {Network} authorization for transaction {TransactionId}", NetworkName, request.TransactionId);

            var networkRequest = new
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

            var content = new StringContent(JsonConvert.SerializeObject(networkRequest), Encoding.UTF8, "application/json");
            var response = await HttpClient.PostAsync("/v1/authorize", content, cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var networkResponse = JsonConvert.DeserializeObject<dynamic>(responseContent);

                return new CardNetworkResponse
                {
                    Success = true,
                    TransactionId = request.TransactionId,
                    AuthorizationCode = networkResponse?.authorizationCode ?? string.Empty,
                    NetworkTransactionId = networkResponse?.networkTransactionId ?? string.Empty,
                    Status = "AUTHORIZED",
                    Message = "Transaction authorized successfully",
                    ProcessedAmount = request.Amount,
                    ProcessedAt = DateTime.UtcNow
                };
            }

            Logger.LogWarning("{Network} authorization failed for transaction {TransactionId}: {StatusCode}", 
                NetworkName, request.TransactionId, response.StatusCode);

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
            Logger.LogError(ex, "Error processing {Network} authorization for transaction {TransactionId}", NetworkName, request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public virtual async Task<CardNetworkResponse> CaptureAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            Logger.LogInformation("Processing {Network} capture for transaction {TransactionId}", NetworkName, request.TransactionId);

            var networkRequest = new
            {
                transactionId = request.TransactionId,
                amount = request.Amount,
                currency = request.Currency
            };

            var content = new StringContent(JsonConvert.SerializeObject(networkRequest), Encoding.UTF8, "application/json");
            var response = await HttpClient.PostAsync("/v1/capture", content, cancellationToken);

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
            Logger.LogError(ex, "Error processing {Network} capture for transaction {TransactionId}", NetworkName, request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public virtual async Task<CardNetworkResponse> RefundAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            Logger.LogInformation("Processing {Network} refund for transaction {TransactionId}", NetworkName, request.TransactionId);

            var networkRequest = new
            {
                transactionId = request.TransactionId,
                amount = request.Amount,
                currency = request.Currency,
                reason = request.Metadata.GetValueOrDefault("reason", "Customer request")
            };

            var content = new StringContent(JsonConvert.SerializeObject(networkRequest), Encoding.UTF8, "application/json");
            var response = await HttpClient.PostAsync("/v1/refund", content, cancellationToken);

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
            Logger.LogError(ex, "Error processing {Network} refund for transaction {TransactionId}", NetworkName, request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public virtual async Task<CardNetworkResponse> VoidAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            Logger.LogInformation("Processing {Network} void for transaction {TransactionId}", NetworkName, request.TransactionId);

            var response = await HttpClient.PostAsync($"/v1/void/{request.TransactionId}", null, cancellationToken);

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
            Logger.LogError(ex, "Error processing {Network} void for transaction {TransactionId}", NetworkName, request.TransactionId);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public virtual async Task<CardValidationResponse> ValidateCardAsync(CardValidationRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            Logger.LogInformation("Validating {Network} card", NetworkName);

            var validationRequest = new
            {
                cardNumber = request.CardNumber,
                expiryDate = request.ExpiryDate,
                cvv = request.CVV
            };

            var content = new StringContent(JsonConvert.SerializeObject(validationRequest), Encoding.UTF8, "application/json");
            var response = await HttpClient.PostAsync("/v1/validate", content, cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var networkResponse = JsonConvert.DeserializeObject<dynamic>(responseContent);

                return new CardValidationResponse
                {
                    IsValid = networkResponse?.isValid ?? false,
                    CardType = NetworkName,
                    IssuerBank = networkResponse?.issuerBank ?? string.Empty,
                    IssuerCountry = networkResponse?.issuerCountry ?? string.Empty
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
            Logger.LogError(ex, "Error validating {Network} card", NetworkName);
            return new CardValidationResponse
            {
                IsValid = false,
                ValidationErrors = new List<string> { ex.Message }
            };
        }
    }

    public virtual async Task<bool> CheckHealthAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var response = await HttpClient.GetAsync("/health", cancellationToken);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            Logger.LogError(ex, "{Network} health check failed", NetworkName);
            return false;
        }
    }
}
