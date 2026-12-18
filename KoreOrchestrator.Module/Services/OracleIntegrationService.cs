using Fabric.Data.Protos.Omniversal;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public class OracleIntegrationService : IOracleIntegrationService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<OracleIntegrationService> _logger;

    public OracleIntegrationService(IConfiguration configuration, ILogger<OracleIntegrationService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<OracleEnrichmentResponse> EnrichEntityDataAsync(OracleEnrichmentRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Enriching entity data for {EntityName} ({EntityType})", 
                request.EntityName, request.EntityType);

            var response = new OracleEnrichmentResponse
            {
                CorrelationId = request.CorrelationId,
                RiskScore = CalculateRiskScore(request),
                FxRate = await GetFxRateAsync(request.Jurisdiction),
                CreditRating = DetermineCreditRating(request),
                Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            };

            response.EnrichedData["entity_name"] = request.EntityName;
            response.EnrichedData["entity_type"] = request.EntityType;
            response.EnrichedData["jurisdiction"] = request.Jurisdiction;
            response.EnrichedData["data_sources"] = string.Join(",", request.DataSources);

            var sanctionsHits = await ScreenSanctionsAsync(request.EntityName, request.Jurisdiction);
            foreach (var hit in sanctionsHits)
            {
                response.SanctionsHits.Add(hit);
            }

            if (response.RiskScore > 0.7)
            {
                response.Flags.Add(new ComplianceFlag
                {
                    FlagType = "HIGH_RISK",
                    Severity = "HIGH",
                    Description = $"Entity {request.EntityName} has high risk score: {response.RiskScore:F2}",
                    Source = "ORACLE_RISK_ENGINE"
                });
            }

            if (request.Jurisdiction == "SANCTIONED")
            {
                response.Flags.Add(new ComplianceFlag
                {
                    FlagType = "SANCTIONED_JURISDICTION",
                    Severity = "CRITICAL",
                    Description = $"Entity operates in sanctioned jurisdiction: {request.Jurisdiction}",
                    Source = "ORACLE_SANCTIONS_DB"
                });
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Oracle enrichment failed for {EntityName}", request.EntityName);
            throw;
        }
    }

    private double CalculateRiskScore(OracleEnrichmentRequest request)
    {
        var baseScore = 0.3;
        
        if (request.Jurisdiction == "UNKNOWN") baseScore += 0.2;
        if (request.EntityType == "BENEFICIARY") baseScore += 0.1;
        if (request.DataSources.Count == 0) baseScore += 0.15;

        return Math.Min(baseScore, 1.0);
    }

    private async Task<double> GetFxRateAsync(string jurisdiction)
    {
        _logger.LogInformation("PRODUCTION: Getting FX rate for jurisdiction {Jurisdiction} via FX rate oracle", jurisdiction);
        
        var fxOracleEndpoint = _configuration["Oracle:FxRateEndpoint"] ?? Environment.GetEnvironmentVariable("FX_ORACLE_ENDPOINT") ?? "";
        var fxApiKey = _configuration["Oracle:FxRateApiKey"] ?? Environment.GetEnvironmentVariable("FX_ORACLE_API_KEY") ?? "";
        
        using var client = new HttpClient() /* V4-AUDIT: migrate to IHttpClientFactory */;
        if (!string.IsNullOrEmpty(fxApiKey))
        {
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {fxApiKey}");
        }
        
        var response = await client.GetAsync($"{fxOracleEndpoint}/api/v1/rates/{jurisdiction}");
        response.EnsureSuccessStatusCode();
        
        var content = await response.Content.ReadAsStringAsync();
        var rateData = System.Text.Json.JsonSerializer.Deserialize<FxRateResponse>(content);
        
        return rateData?.Rate ?? 1.0;
    }
    
    private class FxRateResponse
    {
        public double Rate { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    private string DetermineCreditRating(OracleEnrichmentRequest request)
    {
        return request.EntityType switch
        {
            "ORIGINATOR" => "A",
            "BENEFICIARY" => "BBB",
            "INTERMEDIARY" => "AA",
            _ => "NR"
        };
    }

    private async Task<List<string>> ScreenSanctionsAsync(string entityName, string jurisdiction)
    {
        _logger.LogInformation("PRODUCTION: Screening sanctions for entity {EntityName} in jurisdiction {Jurisdiction}", entityName, jurisdiction);
        
        var sanctionsEndpoint = _configuration["Oracle:SanctionsEndpoint"] ?? Environment.GetEnvironmentVariable("SANCTIONS_SCREENING_ENDPOINT") ?? "";
        var sanctionsApiKey = _configuration["Oracle:SanctionsApiKey"] ?? Environment.GetEnvironmentVariable("SANCTIONS_SCREENING_API_KEY") ?? "";
        
        using var client = new HttpClient() /* V4-AUDIT: migrate to IHttpClientFactory */;
        if (!string.IsNullOrEmpty(sanctionsApiKey))
        {
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {sanctionsApiKey}");
        }
        
        var payload = new { entityName, jurisdiction, lists = new[] { "OFAC", "UN", "EU", "UK" } };
        var response = await client.PostAsJsonAsync($"{sanctionsEndpoint}/api/v1/screen", payload);
        response.EnsureSuccessStatusCode();
        
        var result = await response.Content.ReadFromJsonAsync<SanctionsScreeningResponse>();
        return result?.Hits ?? new List<string>();
    }
    
    private class SanctionsScreeningResponse
    {
        public List<string> Hits { get; set; } = new();
        public string ScreeningId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }
}
