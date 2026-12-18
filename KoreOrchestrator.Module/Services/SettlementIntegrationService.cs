using Fabric.Data.Protos.Omniversal;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Text;
using System.Text.Json;
using System.Security.Cryptography;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// PRODUCTION Settlement Integration Service
/// Integrates with real settlement rails (SWIFT, Fedwire, SEPA) via gRPC fabric services
/// </summary>
public class SettlementIntegrationService : ISettlementIntegrationService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<SettlementIntegrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _fabricEndpoint;
    private readonly string _swiftGatewayEndpoint;

    public SettlementIntegrationService(
        IConfiguration configuration, 
        ILogger<SettlementIntegrationService> logger,
        IHttpClientFactory httpClientFactory)
    {
        _configuration = configuration;
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _fabricEndpoint = _configuration["Settlement:FabricEndpoint"] ?? "https://fabric.korenet.cloud";
        _swiftGatewayEndpoint = _configuration["Settlement:SwiftGatewayEndpoint"] ?? "https://swift-gateway.korenet.cloud";
    }

    public async Task<SettlementOrderResponse> ExecuteSettlementAsync(SettlementOrderRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing settlement for UETR: {Uetr}, Amount: {Amount} {Currency}", 
            request.Uetr, request.Amount, request.Currency);

        var response = new SettlementOrderResponse
        {
            Trn = request.Trn,
            Uetr = request.Uetr,
            CorrelationId = request.CorrelationId
        };

        try
        {
            // Determine settlement rail based on currency and destination
            var settlementRail = DetermineSettlementRail(request);
            _logger.LogInformation("Selected settlement rail: {Rail} for UETR: {Uetr}", settlementRail, request.Uetr);

            // Generate settlement ID via fabric service
            var settlementId = await GenerateSettlementIdAsync(request, ct);
            response.SettlementId = settlementId;

            // Execute settlement based on rail type
            var railResponse = settlementRail switch
            {
                "SWIFT" => await ExecuteSwiftSettlementAsync(request, settlementId, ct),
                "FEDWIRE" => await ExecuteFedwireSettlementAsync(request, settlementId, ct),
                "SEPA" => await ExecuteSepaSettlementAsync(request, settlementId, ct),
                "SAMOS" => await ExecuteSamosSettlementAsync(request, settlementId, ct),
                _ => await ExecuteSwiftSettlementAsync(request, settlementId, ct)
            };

            response.Status = railResponse.Status;
            response.SettlementTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            response.LedgerEntries.Add($"SETTLEMENT_RAIL:{settlementRail}");
            if (!string.IsNullOrWhiteSpace(railResponse.BankReference))
            {
                response.LedgerEntries.Add($"BANK_REFERENCE:{railResponse.BankReference}");
                if (string.Equals(settlementRail, "SWIFT", StringComparison.OrdinalIgnoreCase))
                {
                    response.SwiftAck = railResponse.BankReference;
                }
            }

            if (railResponse.Success)
            {
                _logger.LogInformation("Settlement executed successfully: {SettlementId}, Bank Ref: {BankRef}", 
                    settlementId, railResponse.BankReference);
            }
            else
            {
                _logger.LogWarning("Settlement execution failed: {SettlementId}, Error: {Error}", 
                    settlementId, railResponse.ErrorMessage);
                response.ErrorMessage = railResponse.ErrorMessage;
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Settlement execution error for UETR: {Uetr}", request.Uetr);
            response.ErrorMessage = ex.Message;
            response.Status = "FAILED";
        }

        return response;
    }

    private string DetermineSettlementRail(SettlementOrderRequest request)
    {
        // Determine rail based on currency and destination country
        var currency = request.Currency?.ToUpperInvariant() ?? "USD";
        var destinationCountry = GetMetadataValue(request, "beneficiary_country").ToUpperInvariant();

        return (currency, destinationCountry) switch
        {
            ("USD", "US") => "FEDWIRE",
            ("EUR", var c) when IsSepaCountry(c) => "SEPA",
            ("ZAR", "ZA") => "SAMOS",
            _ => "SWIFT"
        };
    }

    private bool IsSepaCountry(string countryCode)
    {
        var sepaCountries = new HashSet<string> { "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", 
            "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE" };
        return sepaCountries.Contains(countryCode);
    }

    private async Task<string> GenerateSettlementIdAsync(SettlementOrderRequest request, CancellationToken ct)
    {
        try
        {
            var httpClient = _httpClientFactory.CreateClient("Settlement");
            var response = await httpClient.PostAsync(
                $"{_fabricEndpoint}/api/v1/settlement/generate-id?uetr={request.Uetr}", null, ct);

            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, string>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                if (result != null && result.TryGetValue("settlementId", out var settlementId))
                {
                    return settlementId;
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to generate settlement ID via fabric, using cryptographic fallback");
        }

        // Fallback: Generate cryptographically secure settlement ID
        var randomBytes = new byte[8];
        RandomNumberGenerator.Fill(randomBytes);
        return $"SETTLE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(randomBytes).ToUpperInvariant()}";
    }

    private async Task<(bool Success, string Status, string BankReference, string ErrorMessage)> ExecuteSwiftSettlementAsync(
        SettlementOrderRequest request, string settlementId, CancellationToken ct)
    {
        try
        {
            var httpClient = _httpClientFactory.CreateClient("Settlement");
            var payload = new
            {
                settlement_id = settlementId,
                uetr = request.Uetr,
                amount = request.Amount,
                currency = request.Currency,
                beneficiary_account = request.BeneficiaryAccount,
                beneficiary_name = request.BeneficiaryName,
                beneficiary_bic = request.BeneficiaryBankBic,
                ordering_account = request.OriginatorAccount,
                ordering_bic = GetMetadataValue(request, "ordering_bic"),
                remittance_info = GetMetadataValue(request, "remittance_info")
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await httpClient.PostAsync($"{_swiftGatewayEndpoint}/api/v1/swift/mt103", content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                var bankRef = result?.GetValueOrDefault("bankReference")?.ToString() ?? $"SWIFT-{settlementId}";
                return (true, "SETTLED", bankRef, "");
            }

            return (false, "FAILED", "", $"SWIFT gateway returned {response.StatusCode}");
        }
        catch (Exception ex)
        {
            return (false, "FAILED", "", ex.Message);
        }
    }

    private async Task<(bool Success, string Status, string BankReference, string ErrorMessage)> ExecuteFedwireSettlementAsync(
        SettlementOrderRequest request, string settlementId, CancellationToken ct)
    {
        try
        {
            var httpClient = _httpClientFactory.CreateClient("Settlement");
            var payload = new
            {
                settlement_id = settlementId,
                uetr = request.Uetr,
                amount = request.Amount,
                beneficiary_account = request.BeneficiaryAccount,
                beneficiary_routing = GetMetadataValue(request, "beneficiary_routing_number"),
                ordering_account = request.OriginatorAccount
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await httpClient.PostAsync($"{_fabricEndpoint}/api/v1/fedwire/transfer", content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                var bankRef = result?.GetValueOrDefault("fedwireReference")?.ToString() ?? $"FW-{settlementId}";
                return (true, "SETTLED", bankRef, "");
            }

            return (false, "FAILED", "", $"Fedwire gateway returned {response.StatusCode}");
        }
        catch (Exception ex)
        {
            return (false, "FAILED", "", ex.Message);
        }
    }

    private async Task<(bool Success, string Status, string BankReference, string ErrorMessage)> ExecuteSepaSettlementAsync(
        SettlementOrderRequest request, string settlementId, CancellationToken ct)
    {
        try
        {
            var httpClient = _httpClientFactory.CreateClient("Settlement");
            var payload = new
            {
                settlement_id = settlementId,
                uetr = request.Uetr,
                amount = request.Amount,
                beneficiary_iban = GetMetadataValue(request, "beneficiary_iban"),
                beneficiary_bic = request.BeneficiaryBankBic,
                ordering_iban = GetMetadataValue(request, "ordering_iban")
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await httpClient.PostAsync($"{_fabricEndpoint}/api/v1/sepa/transfer", content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                var bankRef = result?.GetValueOrDefault("sepaReference")?.ToString() ?? $"SEPA-{settlementId}";
                return (true, "SETTLED", bankRef, "");
            }

            return (false, "FAILED", "", $"SEPA gateway returned {response.StatusCode}");
        }
        catch (Exception ex)
        {
            return (false, "FAILED", "", ex.Message);
        }
    }

    private async Task<(bool Success, string Status, string BankReference, string ErrorMessage)> ExecuteSamosSettlementAsync(
        SettlementOrderRequest request, string settlementId, CancellationToken ct)
    {
        try
        {
            var httpClient = _httpClientFactory.CreateClient("Settlement");
            var payload = new
            {
                settlement_id = settlementId,
                uetr = request.Uetr,
                amount = request.Amount,
                beneficiary_account = request.BeneficiaryAccount,
                beneficiary_branch = GetMetadataValue(request, "beneficiary_branch_code"),
                ordering_account = request.OriginatorAccount
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await httpClient.PostAsync($"{_fabricEndpoint}/api/v1/samos/transfer", content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                var bankRef = result?.GetValueOrDefault("samosReference")?.ToString() ?? $"SAMOS-{settlementId}";
                return (true, "SETTLED", bankRef, "");
            }

            return (false, "FAILED", "", $"SAMOS gateway returned {response.StatusCode}");
        }
        catch (Exception ex)
        {
            return (false, "FAILED", "", ex.Message);
        }
    }

    private static string GetMetadataValue(SettlementOrderRequest request, string key)
    {
        return request.Metadata.TryGetValue(key, out var value) ? value : string.Empty;
    }
}
