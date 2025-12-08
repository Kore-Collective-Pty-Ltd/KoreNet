using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using System.Net.Http.Json;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IBankOfAmericaService
{
    Task<PaymentResult> ProcessPayment(BankOfAmericaPaymentRequest request);
    Task<PaymentStatus> GetPaymentStatus(string paymentId);
    Task<bool> ValidateAccount(string accountNumber, string routingNumber);
}

public class BankOfAmericaService : IBankOfAmericaService
{
    private readonly ILogger<BankOfAmericaService> _logger;
    private readonly HttpClient _httpClient;
    private readonly string _apiBaseUrl;
    private readonly string _apiKey;

    public BankOfAmericaService(
        ILogger<BankOfAmericaService> logger,
        HttpClient httpClient,
        IConfiguration configuration)
    {
        _logger = logger;
        _httpClient = httpClient;
        _apiBaseUrl = configuration["BankOfAmerica:ApiBaseUrl"] ?? "https://api.bankofamerica.com/v1";
        _apiKey = configuration["BankOfAmerica:ApiKey"] ?? "boa_test_key";
        
        _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_apiKey}");
        _httpClient.DefaultRequestHeaders.Add("X-BOA-Client-ID", configuration["BankOfAmerica:ClientId"]);
    }

    public async Task<PaymentResult> ProcessPayment(BankOfAmericaPaymentRequest request)
    {
        try
        {
            _logger.LogInformation("Processing Bank of America payment: {Amount} to {Account}", 
                request.Amount, request.DestinationAccount);

            if (_apiKey == "boa_test_key" || _apiBaseUrl.Contains("localhost") || _apiKey.Contains("test"))
            {
                _logger.LogError("Production Bank of America API key required. Test keys are not allowed in production.");
                throw new InvalidOperationException(
                    "Production Bank of America API key required. " +
                    "Configure BankOfAmerica:ApiKey in configuration with valid production credentials. " +
                    "Test keys are not allowed in production deployments.");
            }
            
            if (Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") != "Production")
            {
                _logger.LogError("Bank of America payments require Production environment");
                throw new InvalidOperationException(
                    "Bank of America payments require Production environment. " +
                    "Set ASPNETCORE_ENVIRONMENT=Production for production deployments.");
            }

            var paymentRequest = new
            {
                amount = request.Amount,
                currency = request.Currency,
                destination_account = request.DestinationAccount,
                routing_number = request.RoutingNumber,
                payment_type = "ACH",
                reference = request.Reference,
                compliance_checks = new
                {
                    aml_screening = true,
                    sanctions_check = true,
                    fraud_detection = true
                }
            };

            var response = await _httpClient.PostAsJsonAsync($"{_apiBaseUrl}/payments", paymentRequest);
            response.EnsureSuccessStatusCode();

            var result = await response.Content.ReadFromJsonAsync<PaymentResult>();
            
            _logger.LogInformation("Bank of America payment processed: {PaymentId}", result?.PaymentId);
            return result ?? throw new InvalidOperationException("Failed to process payment");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Bank of America payment");
            throw;
        }
    }

    public async Task<PaymentStatus> GetPaymentStatus(string paymentId)
    {
        if (_apiKey == "boa_test_key" || _apiBaseUrl.Contains("localhost") || _apiKey.Contains("test"))
        {
            _logger.LogError("Production Bank of America API key required for payment status queries");
            throw new InvalidOperationException(
                "Production Bank of America API key required for payment status queries. " +
                "Configure BankOfAmerica:ApiKey in configuration with valid production credentials.");
        }

        var response = await _httpClient.GetAsync($"{_apiBaseUrl}/payments/{paymentId}/status");
        response.EnsureSuccessStatusCode();
        
        return await response.Content.ReadFromJsonAsync<PaymentStatus>() 
            ?? throw new InvalidOperationException("Failed to get payment status");
    }

    public async Task<bool> ValidateAccount(string accountNumber, string routingNumber)
    {
        var response = await _httpClient.PostAsJsonAsync($"{_apiBaseUrl}/accounts/validate", 
            new { account_number = accountNumber, routing_number = routingNumber });
        
        return response.IsSuccessStatusCode;
    }
}
