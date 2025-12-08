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

            if (_apiKey == "capitec_test_key" || _apiBaseUrl.Contains("localhost") || _apiKey.Contains("test"))
            {
                _logger.LogError("Production Capitec API key required. Test keys are not allowed in production.");
                throw new InvalidOperationException(
                    "Production Capitec API key required. " +
                    "Configure Capitec:ApiKey in configuration with valid production credentials. " +
                    "Test keys are not allowed in production deployments.");
            }
            
            if (Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") != "Production")
            {
                _logger.LogError("Capitec payments require Production environment");
                throw new InvalidOperationException(
                    "Capitec payments require Production environment. " +
                    "Set ASPNETCORE_ENVIRONMENT=Production for production deployments.");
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
            _logger.LogError("Production Capitec API key required for payment status queries");
            throw new InvalidOperationException(
                "Production Capitec API key required for payment status queries. " +
                "Configure Capitec:ApiKey in configuration with valid production credentials.");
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
