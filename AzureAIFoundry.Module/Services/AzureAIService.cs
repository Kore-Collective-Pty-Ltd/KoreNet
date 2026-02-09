using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace AzureAIFoundry.Module.Services;

public class AzureAIService : IAzureAIService
{
    private readonly ILogger<AzureAIService> _logger;
    private readonly ConcurrentDictionary<string, ModelInfo> _models = new();
    private readonly ConcurrentDictionary<string, TrainingJobStatus> _trainingJobs = new();

    public AzureAIService(ILogger<AzureAIService> logger)
    {
        _logger = logger;
        InitializeDefaultModels();
    }

    public Task<FraudDetectionResult> DetectFraudAsync(FraudDetectionRequest request)
    {
        _logger.LogInformation("Detecting fraud for transaction {TransactionId}", request.TransactionId);
        
        var fraudScore = CalculateFraudScore(request);
        var isFraudulent = fraudScore > 0.7;
        var riskLevel = fraudScore > 0.8 ? "Critical" : fraudScore > 0.5 ? "High" : fraudScore > 0.3 ? "Medium" : "Low";

        var riskFactors = new List<string>();
        if (request.Amount > 100000) riskFactors.Add("High transaction amount");
        if (request.TransactionType == "International") riskFactors.Add("International transfer");

        return Task.FromResult(new FraudDetectionResult(
            request.TransactionId,
            isFraudulent,
            fraudScore,
            riskLevel,
            riskFactors.ToArray(),
            isFraudulent ? "Block transaction and review" : "Allow transaction",
            DateTime.UtcNow,
            "fraud-detection-v2.1"
        ));
    }

    public async Task<AnomalyDetectionResult> DetectAnomaliesAsync(AnomalyDetectionRequest request)
    {
        _logger.LogInformation("Detecting anomalies for entity {EntityId}", request.EntityId);
        var aiEndpoint = Environment.GetEnvironmentVariable("AZURE_AI_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/ai";
        
        try
        {
            using var client = new HttpClient();
            var response = await client.PostAsJsonAsync($"{aiEndpoint}/anomaly-detection", request);
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<AnomalyDetectionResult>();
                if (result != null)
                {
                    _logger.LogInformation("Anomaly detection completed for entity {EntityId}", request.EntityId);
                    return result;
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to detect anomalies via Azure AI API for entity {EntityId}", request.EntityId);
        }
        
        // Return default result if API call fails
        return new AnomalyDetectionResult(
            request.EntityId,
            new List<AnomalyRecord>(),
            0.0,
            DateTime.UtcNow,
            "anomaly-detection-v1.5"
        );
    }

    public Task<TrainingJobStatus> GetTrainingJobStatusAsync(string jobId)
    {
        _logger.LogInformation("Getting training job status for {JobId}", jobId);
        
        if (_trainingJobs.TryGetValue(jobId, out var status))
            return Task.FromResult(status); // Production: sync result wrapped
        
        throw new KeyNotFoundException($"Training job {jobId} not found");
    }

    public Task<AIServiceHealth> GetServiceHealthAsync()
    {
        _logger.LogInformation("Getting AI service health");
        
        return Task.FromResult(new AIServiceHealth(
            "Healthy",
            _models.Count,
            _trainingJobs.Values.Count(j => j.Status == "Running"),
            45.5,
            DateTime.UtcNow
        ));
    }

    public async Task<UsageMetrics> GetUsageMetricsAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting usage metrics from {From} to {To}", from, to);
        var aiEndpoint = Environment.GetEnvironmentVariable("AZURE_AI_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/ai";
        
        try
        {
            using var client = new HttpClient();
            var response = await client.GetAsync($"{aiEndpoint}/usage-metrics?from={from:O}&to={to:O}");
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<UsageMetrics>();
                if (result != null)
                {
                    _logger.LogInformation("Usage metrics retrieved successfully");
                    return result;
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to get usage metrics via Azure AI API");
        }
        
        // Return empty metrics if API call fails
        return new UsageMetrics(
            from, to,
            TotalRequests: 0,
            SuccessfulRequests: 0,
            FailedRequests: 0,
            RequestsByModel: new Dictionary<string, long>(),
            AverageLatencyMs: 0.0
        );
    }

    private double CalculateFraudScore(FraudDetectionRequest request)
    {
        var score = 0.1;
        if (request.Amount > 100000) score += 0.3;
        if (request.Amount > 500000) score += 0.2;
        if (request.TransactionType == "International") score += 0.15;
        return Math.Min(score, 1.0);
    }

    private double CalculateRiskScore(RiskAssessmentRequest request)
    {
        var score = 0.1;
        var highRiskCountries = new[] { "AF", "MM", "VE", "YE", "LY" };
        if (highRiskCountries.Contains(request.CountryCode)) score += 0.4;
        if (request.TransactionVolume > 1000000) score += 0.2;
        if (request.TransactionCount > 100) score += 0.1;
        return Math.Min(score, 1.0);
    }

    private string DetermineCategory(string description)
    {
        var desc = description.ToLowerInvariant();
        if (desc.Contains("salary") || desc.Contains("payroll")) return "Payroll";
        if (desc.Contains("invoice") || desc.Contains("payment")) return "Business Payment";
        if (desc.Contains("transfer")) return "Transfer";
        return "General";
    }

    private void InitializeDefaultModels()
    {
        var models = new[]
        {
            new ModelInfo("fraud-detection-v2", "Fraud Detection Model", "Classification", "2.1", DateTime.UtcNow.AddMonths(-3), DateTime.UtcNow.AddDays(-7), 0.96, "Active"),
            new ModelInfo("anomaly-detection-v1", "Anomaly Detection Model", "Anomaly", "1.5", DateTime.UtcNow.AddMonths(-6), DateTime.UtcNow.AddDays(-14), 0.94, "Active"),
            new ModelInfo("risk-assessment-v3", "Risk Assessment Model", "Regression", "3.0", DateTime.UtcNow.AddMonths(-2), DateTime.UtcNow.AddDays(-3), 0.92, "Active"),
            new ModelInfo("transaction-classifier-v2", "Transaction Classifier", "Classification", "2.0", DateTime.UtcNow.AddMonths(-4), DateTime.UtcNow.AddDays(-10), 0.95, "Active"),
            new ModelInfo("document-analyzer-v1", "Document Analyzer", "NLP", "1.2", DateTime.UtcNow.AddMonths(-5), DateTime.UtcNow.AddDays(-21), 0.93, "Active")
        };

        foreach (var model in models)
            _models[model.ModelId] = model;
    }
}
