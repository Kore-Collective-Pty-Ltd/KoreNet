using Fabric.Data.Protos.Omniversal;
using Common.Fabric.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public class AIIntegrationService : IAIIntegrationService
{
    private readonly ISniffSniffService _sniffSniffService;
    private readonly IHummingbirdService _hummingbirdService;
    private readonly IKoreAIService _koreAIService;
    private readonly IDevinAIService _devinAIService;
    private readonly INvidiaAIFoundryService _nvidiaService;
    private readonly IConfiguration _configuration;
    private readonly ILogger<AIIntegrationService> _logger;

    public AIIntegrationService(
        ISniffSniffService sniffSniffService,
        IHummingbirdService hummingbirdService,
        IKoreAIService koreAIService,
        IDevinAIService devinAIService,
        INvidiaAIFoundryService nvidiaService,
        IConfiguration configuration,
        ILogger<AIIntegrationService> logger)
    {
        _sniffSniffService = sniffSniffService;
        _hummingbirdService = hummingbirdService;
        _koreAIService = koreAIService;
        _devinAIService = devinAIService;
        _nvidiaService = nvidiaService;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<AIAnalysisResponse> AnalyzeTransactionAsync(AIAnalysisRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("AI analysis for KoreId: {KoreId}, Type: {AnalysisType}", 
                request.KoreId, request.AnalysisType);

            var response = new AIAnalysisResponse
            {
                CorrelationId = request.CorrelationId
            };

            var tasks = new List<Task<(string modelName, double score, List<string> anomalies)>>();

            if (request.ModelNames.Count == 0 || request.ModelNames.Contains("SNIFFSNIFF"))
            {
                tasks.Add(RunSniffSniffAnalysisAsync(request, ct));
            }

            if (request.ModelNames.Count == 0 || request.ModelNames.Contains("HUMMINGBIRD"))
            {
                tasks.Add(RunHummingbirdAnalysisAsync(request, ct));
            }

            if (request.ModelNames.Count == 0 || request.ModelNames.Contains("KOREAI"))
            {
                tasks.Add(RunKoreAIAnalysisAsync(request, ct));
            }

            if (request.ModelNames.Count == 0 || request.ModelNames.Contains("DEVINAI"))
            {
                tasks.Add(RunDevinAIAnalysisAsync(request, ct));
            }

            if (request.ModelNames.Contains("NVIDIA_FOUNDRY"))
            {
                tasks.Add(RunNvidiaFoundryAnalysisAsync(request, ct));
            }

            var results = await Task.WhenAll(tasks);

            foreach (var (modelName, score, anomalies) in results)
            {
                response.ModelScores[modelName] = score;
                foreach (var anomaly in anomalies)
                {
                    response.Anomalies.Add($"[{modelName}] {anomaly}");
                }
            }

            response.FraudScore = results.Average(r => r.score);
            response.RiskScore = CalculateRiskScore(response.FraudScore, request);

            (response.Recommendation, response.Reasoning) = DetermineRecommendation(response);

            _logger.LogInformation("AI analysis completed: Fraud={FraudScore:F2}, Risk={RiskScore:F2}, Recommendation={Recommendation}", 
                response.FraudScore, response.RiskScore, response.Recommendation);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "AI analysis failed for KoreId: {KoreId}", request.KoreId);
            throw;
        }
    }

    private async Task<(string, double, List<string>)> RunSniffSniffAnalysisAsync(AIAnalysisRequest request, CancellationToken ct)
    {
        try
        {
            var result = await _sniffSniffService.AnalyzePatternAsync(new { data = new object[] { request.KoreId, request.Features.ToDictionary(kvp => kvp.Key, kvp => kvp.Value) } }, ct);

            return ("SNIFFSNIFF", ((dynamic)result).Score, ((IEnumerable<string>)((dynamic)result).Anomalies).ToList());
        }
        catch
        {
            return ("SNIFFSNIFF", 0.5, new List<string> { "Analysis unavailable" });
        }
    }

    private async Task<(string, double, List<string>)> RunHummingbirdAnalysisAsync(AIAnalysisRequest request, CancellationToken ct)
    {
        try
        {
            var result = await _hummingbirdService.AnalyzeBehaviorAsync(new { data = new object[] { request.KoreId, request.PersonaType, request.Features.ToDictionary(kvp => kvp.Key, kvp => kvp.Value) } }, ct);

            return ("HUMMINGBIRD", (double)((dynamic)result).BehaviorScore, ((IEnumerable<string>)((dynamic)result).BehaviorAnomalies).ToList());
        }
        catch
        {
            return ("HUMMINGBIRD", 0.5, new List<string> { "Analysis unavailable" });
        }
    }

    private async Task<(string, double, List<string>)> RunKoreAIAnalysisAsync(AIAnalysisRequest request, CancellationToken ct)
    {
        try
        {
            var result = await _koreAIService.AnalyzeRiskAsync(new { data = new object[] { request.KoreId, request.Features.ToDictionary(kvp => kvp.Key, kvp => kvp.Value) } }, ct);

            return ("KOREAI", (double)((dynamic)result).RiskScore, ((IEnumerable<string>)((dynamic)result).RiskFactors).ToList());
        }
        catch
        {
            return ("KOREAI", 0.5, new List<string> { "Analysis unavailable" });
        }
    }

    private async Task<(string, double, List<string>)> RunDevinAIAnalysisAsync(AIAnalysisRequest request, CancellationToken ct)
    {
        try
        {
            var result = await _devinAIService.AnalyzeComplianceAsync(new { data = new object[] { request.KoreId, request.Features.ToDictionary(kvp => kvp.Key, kvp => kvp.Value) } }, ct);

            return ("DEVINAI", (double)((dynamic)result).ComplianceScore, ((IEnumerable<string>)((dynamic)result).ComplianceIssues).ToList());
        }
        catch
        {
            return ("DEVINAI", 0.5, new List<string> { "Analysis unavailable" });
        }
    }

    private async Task<(string, double, List<string>)> RunNvidiaFoundryAnalysisAsync(AIAnalysisRequest request, CancellationToken ct)
    {
        try
        {
            var result = await _nvidiaService.AnalyzeAdvancedAsync(new { data = new object[] { request.KoreId, request.AnalysisType, request.Features.ToDictionary(kvp => kvp.Key, kvp => kvp.Value) } }, ct);

            return ("NVIDIA_FOUNDRY", (double)((dynamic)result).AdvancedScore, ((IEnumerable<string>)((dynamic)result).Insights).ToList());
        }
        catch
        {
            return ("NVIDIA_FOUNDRY", 0.5, new List<string> { "Analysis unavailable" });
        }
    }

    private double CalculateRiskScore(double fraudScore, AIAnalysisRequest request)
    {
        var riskScore = fraudScore;

        if (request.PersonaType == "SOVEREIGN") riskScore *= 0.8; // Lower risk for sovereign
        if (request.PersonaType == "RETAIL") riskScore *= 1.2; // Higher risk for retail

        if (request.Features.ContainsKey("amount"))
        {
            if (double.TryParse(request.Features["amount"], out var amount))
            {
                if (amount > 1000000) riskScore *= 1.1; // Higher risk for large amounts
            }
        }

        return Math.Min(riskScore, 1.0);
    }

    private (string recommendation, string reasoning) DetermineRecommendation(AIAnalysisResponse response)
    {
        if (response.FraudScore > 0.8)
        {
            return ("REJECT", $"High fraud score ({response.FraudScore:F2}) with {response.Anomalies.Count} anomalies detected");
        }
        else if (response.FraudScore > 0.6)
        {
            return ("REVIEW", $"Moderate fraud score ({response.FraudScore:F2}) requires manual review");
        }
        else
        {
            return ("APPROVE", $"Low fraud score ({response.FraudScore:F2}), transaction appears legitimate");
        }
    }
}
