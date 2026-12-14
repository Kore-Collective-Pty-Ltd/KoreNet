using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreOrchestrator.Module.Services.Implementations;

public class ComplianceIntegrationService : FabricIntegrationBase, IComplianceIntegrationService
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _complianceEndpoint;

    public ComplianceIntegrationService(
        IConfiguration configuration,
        ILogger<ComplianceIntegrationService> logger,
        IHttpClientFactory httpClientFactory)
        : base(
            "Compliance",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
        _httpClientFactory = httpClientFactory;
        _complianceEndpoint = configuration["Compliance:Endpoint"] ?? "https://compliance.korenet.cloud";
    }

    public async Task<ComplianceResponse> ValidateComplianceAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Validating compliance for KoreId: {KoreId}", request.KoreId);

        var response = new ComplianceResponse
        {
            KoreId = request.KoreId,
            RequestTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
        };

        try
        {
            // Generate compliance check ID via KoreID service
            response.ComplianceCheckId = await GenerateComplianceIdAsync("COMPLIANCE", ct);

            var httpClient = _httpClientFactory.CreateClient("Compliance");

            // Perform all compliance checks in parallel
            var amlTask = PerformAMLCheckInternalAsync(httpClient, request, ct);
            var kycTask = PerformKYCCheckInternalAsync(httpClient, request, ct);
            var sanctionsTask = PerformSanctionsCheckInternalAsync(httpClient, request, ct);
            var pepTask = PerformPEPCheckInternalAsync(httpClient, request, ct);

            await Task.WhenAll(amlTask, kycTask, sanctionsTask, pepTask);

            response.AMLResult = await amlTask;
            response.KYCResult = await kycTask;
            response.SanctionsResult = await sanctionsTask;
            response.PEPResult = await pepTask;

            // Calculate overall risk score based on individual checks
            response.OverallRiskScore = CalculateOverallRiskScore(response);
            response.IsCompliant = response.OverallRiskScore < 70 && 
                                   response.AMLResult.Passed && 
                                   response.SanctionsResult.Passed;
            response.CompletedTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            _logger.LogInformation("Compliance validation completed for KoreId: {KoreId}, Compliant: {IsCompliant}, RiskScore: {RiskScore}",
                request.KoreId, response.IsCompliant, response.OverallRiskScore);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Compliance validation failed for KoreId: {KoreId}", request.KoreId);
            response.IsCompliant = false;
            response.ErrorMessage = ex.Message;
        }

        return response;
    }

    public async Task<ComplianceResponse> PerformAMLCheckAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Performing AML check for KoreId: {KoreId}", request.KoreId);

        var response = new ComplianceResponse
        {
            KoreId = request.KoreId,
            RequestTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
        };

        try
        {
            response.ComplianceCheckId = await GenerateComplianceIdAsync("AML", ct);

            var httpClient = _httpClientFactory.CreateClient("Compliance");
            response.AMLResult = await PerformAMLCheckInternalAsync(httpClient, request, ct);
            
            response.IsCompliant = response.AMLResult.Passed;
            response.OverallRiskScore = response.AMLResult.RiskScore;
            response.CompletedTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            _logger.LogInformation("AML check completed for KoreId: {KoreId}, Passed: {Passed}, RiskScore: {RiskScore}",
                request.KoreId, response.AMLResult.Passed, response.AMLResult.RiskScore);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "AML check failed for KoreId: {KoreId}", request.KoreId);
            response.IsCompliant = false;
            response.ErrorMessage = ex.Message;
        }

        return response;
    }

    private async Task<ComplianceCheckResult> PerformAMLCheckInternalAsync(HttpClient httpClient, ComplianceRequest request, CancellationToken ct)
    {
        try
        {
            var payload = new
            {
                kore_id = request.KoreId,
                entity_name = request.EntityName,
                entity_type = request.EntityType,
                country = request.Country,
                amount = request.Amount,
                currency = request.Currency
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await httpClient.PostAsync($"{_complianceEndpoint}/api/v1/aml/screen", content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                return new ComplianceCheckResult
                {
                    CheckType = "AML",
                    Passed = result?.GetValueOrDefault("passed")?.ToString()?.ToLower() == "true",
                    RiskScore = int.TryParse(result?.GetValueOrDefault("riskScore")?.ToString(), out var score) ? score : 0,
                    Details = result?.GetValueOrDefault("details")?.ToString() ?? "AML screening completed"
                };
            }

            _logger.LogWarning("AML service returned {StatusCode}, using fallback validation", response.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "AML service unavailable, using fallback validation");
        }

        // Fail closed: service unavailable means check cannot pass
        return new ComplianceCheckResult
        {
            CheckType = "AML",
            Passed = false,
            RiskScore = 100,
            Details = "AML screening failed — service unavailable, manual review required before proceeding"
        };
    }

    private async Task<ComplianceCheckResult> PerformKYCCheckInternalAsync(HttpClient httpClient, ComplianceRequest request, CancellationToken ct)
    {
        try
        {
            var payload = new
            {
                kore_id = request.KoreId,
                entity_name = request.EntityName,
                entity_type = request.EntityType,
                country = request.Country
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await httpClient.PostAsync($"{_complianceEndpoint}/api/v1/kyc/verify", content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                return new ComplianceCheckResult
                {
                    CheckType = "KYC",
                    Passed = result?.GetValueOrDefault("verified")?.ToString()?.ToLower() == "true",
                    RiskScore = int.TryParse(result?.GetValueOrDefault("riskScore")?.ToString(), out var score) ? score : 0,
                    Details = result?.GetValueOrDefault("details")?.ToString() ?? "KYC verification completed"
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KYC service unavailable, using fallback validation");
        }

        // Fail closed: service unavailable means check cannot pass
        return new ComplianceCheckResult
        {
            CheckType = "KYC",
            Passed = false,
            RiskScore = 100,
            Details = "KYC verification failed — service unavailable, manual review required before proceeding"
        };
    }

    private async Task<ComplianceCheckResult> PerformSanctionsCheckInternalAsync(HttpClient httpClient, ComplianceRequest request, CancellationToken ct)
    {
        try
        {
            var payload = new
            {
                kore_id = request.KoreId,
                entity_name = request.EntityName,
                country = request.Country
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await httpClient.PostAsync($"{_complianceEndpoint}/api/v1/sanctions/screen", content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                return new ComplianceCheckResult
                {
                    CheckType = "SANCTIONS",
                    Passed = result?.GetValueOrDefault("clear")?.ToString()?.ToLower() == "true",
                    RiskScore = int.TryParse(result?.GetValueOrDefault("riskScore")?.ToString(), out var score) ? score : 0,
                    Details = result?.GetValueOrDefault("details")?.ToString() ?? "Sanctions screening completed"
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Sanctions service unavailable, using fallback validation");
        }

        // Fail closed: sanctions service unavailable means check cannot pass
        return new ComplianceCheckResult
        {
            CheckType = "SANCTIONS",
            Passed = false,
            RiskScore = 100,
            Details = "Sanctions screening failed — service unavailable, manual review required before proceeding"
        };
    }

    private async Task<ComplianceCheckResult> PerformPEPCheckInternalAsync(HttpClient httpClient, ComplianceRequest request, CancellationToken ct)
    {
        try
        {
            var payload = new
            {
                kore_id = request.KoreId,
                entity_name = request.EntityName,
                country = request.Country
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            var response = await httpClient.PostAsync($"{_complianceEndpoint}/api/v1/pep/screen", content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                return new ComplianceCheckResult
                {
                    CheckType = "PEP",
                    Passed = result?.GetValueOrDefault("clear")?.ToString()?.ToLower() == "true",
                    RiskScore = int.TryParse(result?.GetValueOrDefault("riskScore")?.ToString(), out var score) ? score : 0,
                    Details = result?.GetValueOrDefault("details")?.ToString() ?? "PEP screening completed"
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "PEP service unavailable, using fallback validation");
        }

        // Fail closed: PEP service unavailable means check cannot pass
        return new ComplianceCheckResult
        {
            CheckType = "PEP",
            Passed = false,
            RiskScore = 100,
            Details = "PEP screening failed — service unavailable, manual review required before proceeding"
        };
    }

    private int CalculateOverallRiskScore(ComplianceResponse response)
    {
        var scores = new List<int>();
        
        if (response.AMLResult != null) scores.Add(response.AMLResult.RiskScore);
        if (response.KYCResult != null) scores.Add(response.KYCResult.RiskScore);
        if (response.SanctionsResult != null) scores.Add(response.SanctionsResult.RiskScore * 2); // Weight sanctions higher
        if (response.PEPResult != null) scores.Add(response.PEPResult.RiskScore);

        return scores.Count > 0 ? (int)scores.Average() : 0;
    }

    private async Task<string> GenerateComplianceIdAsync(string prefix, CancellationToken ct)
    {
        try
        {
            var httpClient = _httpClientFactory.CreateClient("KoreID");
            var response = await httpClient.PostAsync(
                $"https://id.korenet.cloud/api/v1/generate?prefix={prefix}", null, ct);

            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<Dictionary<string, string>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                if (result != null && result.TryGetValue("koreId", out var koreId))
                {
                    return koreId;
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to generate compliance ID via KoreID service, using cryptographic fallback");
        }

        // Fallback: Generate cryptographically secure ID
        var randomBytes = new byte[16];
        RandomNumberGenerator.Fill(randomBytes);
        return $"{prefix}-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(randomBytes).ToUpperInvariant().Substring(0, 12)}";
    }

    public async Task<ComplianceResponse> GenerateComplianceReportAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Generating compliance report for KoreId: {KoreId}", request.KoreId);

        // Run full compliance validation to build the report
        var validationResult = await ValidateComplianceAsync(request, ct);

        // Enrich with report metadata
        validationResult.ComplianceCheckId = await GenerateComplianceIdAsync("REPORT", ct);
        validationResult.CompletedTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

        _logger.LogInformation("Compliance report generated for KoreId: {KoreId}, Compliant: {IsCompliant}",
            request.KoreId, validationResult.IsCompliant);

        return validationResult;
    }

    public async Task<ComplianceResponse> ValidateTransactionAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        return await ValidateComplianceAsync(request, ct);
    }

    public async Task<ComplianceResponse> ValidateCustomerAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        return await ValidateComplianceAsync(request, ct);
    }

    public async Task<ComplianceResponse> ValidateTransactionComplianceAsync(ComplianceRequest request, CancellationToken ct = default)
    {
        return await ValidateComplianceAsync(request, ct);
    }
}

// ComplianceCheckResult is defined in Models/ExtendedOrchestratorModels.cs
