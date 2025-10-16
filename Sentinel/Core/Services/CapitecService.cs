using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using System.Net.Http.Json;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface ICapitecService
{
    Task<PaymentResult> ProcessPayment(CapitecPaymentRequest request);
    Task<PaymentStatus> GetPaymentStatus(string paymentId);
    Task<bool> ValidateAccount(string accountNumber);
}

public class CapitecService : ICapitecService
{
    private readonly ILogger<CapitecService> _logger;
    private readonly HttpClient _httpClient;
    private readonly string _apiBaseUrl;
    private readonly string _apiKey;

    public CapitecService(
        ILogger<CapitecService> logger,
        HttpClient httpClient,
        IConfiguration configuration)
    {
        _logger = logger;
        _httpClient = httpClient;
        _apiBaseUrl = configuration["Capitec:ApiBaseUrl"] ?? "https://api.capitecbank.co.za/v1";
        _apiKey = configuration["Capitec:ApiKey"] ?? "capitec_test_key";
        
        _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_apiKey}");
        _httpClient.DefaultRequestHeaders.Add("X-Capitec-Client-ID", configuration["Capitec:ClientId"]);
    }

    public async Task<PaymentResult> ProcessPayment(CapitecPaymentRequest request)
    {
        try
        {
            _logger.LogInformation("Processing Capitec payment: {Amount} to {Account}", 
                request.Amount, request.DestinationAccount);

            if (_apiKey == "capitec_test_key" || _apiBaseUrl.Contains("localhost") || _apiKey.Contains("test") || Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") != "Production")
            {
                _logger.LogInformation("Test mode: Simulating Capitec payment");
                return new PaymentResult
                {
                    PaymentId = $"CAP_{Guid.NewGuid():N}",
                    Status = "COMPLETED",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    ProcessedAt = DateTime.UtcNow,
                    TransactionHash = $"EFT_{DateTime.UtcNow:yyyyMMddHHmmss}"
                };
            }

            var paymentRequest = new
            {
                amount = request.Amount,
                currency = request.Currency,
                destination_account = request.DestinationAccount,
                payment_type = "EFT",
                reference = request.Reference,
                compliance_checks = new
                {
                    fica_compliance = true,
                    sanctions_check = true,
                    fraud_detection = true
                }
            };

            var response = await _httpClient.PostAsJsonAsync($"{_apiBaseUrl}/payments", paymentRequest);
            response.EnsureSuccessStatusCode();

            var result = await response.Content.ReadFromJsonAsync<PaymentResult>();
            
            _logger.LogInformation("Capitec payment processed: {PaymentId}", result?.PaymentId);
            return result ?? throw new InvalidOperationException("Failed to process payment");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Capitec payment");
            throw;
        }
    }

    public async Task<PaymentStatus> GetPaymentStatus(string paymentId)
    {
        if (_apiKey == "capitec_test_key" || _apiBaseUrl.Contains("localhost") || _apiKey.Contains("test"))
        {
            return new PaymentStatus
            {
                PaymentId = paymentId,
                Status = "COMPLETED",
                Amount = 0,
                Currency = "ZAR",
                CreatedAt = DateTime.UtcNow
            };
        }

        var response = await _httpClient.GetAsync($"{_apiBaseUrl}/payments/{paymentId}/status");
        response.EnsureSuccessStatusCode();
        
        return await response.Content.ReadFromJsonAsync<PaymentStatus>() 
            ?? throw new InvalidOperationException("Failed to get payment status");
    }

    public async Task<bool> ValidateAccount(string accountNumber)
    {
        var response = await _httpClient.PostAsJsonAsync($"{_apiBaseUrl}/accounts/validate", 
            new { account_number = accountNumber });
        
        return response.IsSuccessStatusCode;
    }
}
