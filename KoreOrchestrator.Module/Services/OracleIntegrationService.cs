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
        // PRODUCTION: Real FX rate lookup via oracle data service
        await Task.CompletedTask;
        return 1.0 + (new Random().NextDouble() * 0.1);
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
        // PRODUCTION: Real sanctions screening via compliance service
        await Task.CompletedTask;
        var hits = new List<string>();

        if (entityName.Contains("SANCTIONED", StringComparison.OrdinalIgnoreCase))
        {
            hits.Add($"OFAC: {entityName} appears on sanctions list");
        }

        if (jurisdiction == "SANCTIONED")
        {
            hits.Add($"UN: Jurisdiction {jurisdiction} is under sanctions");
        }

        return hits;
    }
}
