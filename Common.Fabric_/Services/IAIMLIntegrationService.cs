using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IFraudScoringService
    {
        Task<FraudScoringResult> CalculateFraudScoreAsync(FraudScoringRequest request, CancellationToken ct = default);
        Task<FraudScoringResult> AnalyzeTransactionPatternAsync(string koreId, List<TransactionPattern> recentTransactions, CancellationToken ct = default);
    }

    public interface IAnomalyDetectionService
    {
        Task<AnomalyDetectionResult> DetectAnomaliesAsync(AnomalyDetectionRequest request, CancellationToken ct = default);
        Task<AnomalyDetectionResult> AnalyzeBehaviorAsync(string koreId, List<BehaviorDataPoint> behaviorData, CancellationToken ct = default);
    }

    public interface IAIInsightsService
    {
        Task<AIInsightsResult> GenerateInsightsAsync(AIInsightsRequest request, CancellationToken ct = default);
        Task<PredictiveAnalysisResult> PredictTrendAsync(PredictiveAnalysisRequest request, CancellationToken ct = default);
    }

    public interface INvidiaAIFoundryService
    {
        Task<NvidiaAIResponse> ProcessWithNvidiaAIAsync(NvidiaAIRequest request, CancellationToken ct = default);
        Task<NvidiaAIResponse> RunInferenceAsync(string modelName, Dictionary<string, object> inputs, CancellationToken ct = default);
        Task IntegrateModuleAsync(string moduleName);
    }

    public class FraudScoringRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string OriginatorAccount { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class FraudScoringResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public double FraudScore { get; set; }
        public string RiskLevel { get; set; } = "LOW";
        public List<string> RiskFactors { get; set; } = new();
        public List<string> DetectedPatterns { get; set; } = new();
        public string Recommendation { get; set; } = "APPROVE";
        public bool RequiresManualReview { get; set; }
        public Dictionary<string, double> FeatureScores { get; set; } = new();
    }

    public class TransactionPattern
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string TransactionType { get; set; } = string.Empty;
    }

    public class AnomalyDetectionRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string EntityType { get; set; } = "TRANSACTION";
        public Dictionary<string, object> Features { get; set; } = new();
        public List<HistoricalDataPoint> HistoricalData { get; set; } = new();
        public string DetectionMode { get; set; } = "REALTIME";
    }

    public class AnomalyDetectionResult
    {
        public bool IsAnomaly { get; set; }
        public double AnomalyScore { get; set; }
        public string AnomalyType { get; set; } = string.Empty;
        public List<string> AnomalyReasons { get; set; } = new();
        public double Confidence { get; set; }
        public string Recommendation { get; set; } = string.Empty;
        public Dictionary<string, double> FeatureDeviations { get; set; } = new();
    }

    public class BehaviorDataPoint
    {
        public DateTime Timestamp { get; set; }
        public string ActivityType { get; set; } = string.Empty;
        public Dictionary<string, object> Attributes { get; set; } = new();
    }

    public class HistoricalDataPoint
    {
        public DateTime Timestamp { get; set; }
        public Dictionary<string, double> Values { get; set; } = new();
    }

    public class AIInsightsRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string InsightType { get; set; } = "GENERAL";
        public Dictionary<string, object> Context { get; set; } = new();
        public List<string> RequestedInsights { get; set; } = new();
    }

    public class AIInsightsResult
    {
        public List<Insight> Insights { get; set; } = new();
        public Dictionary<string, object> Recommendations { get; set; } = new();
        public double ConfidenceScore { get; set; }
    }

    public class Insight
    {
        public string InsightType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public double Confidence { get; set; }
        public string Severity { get; set; } = "INFO";
        public Dictionary<string, object> Details { get; set; } = new();
    }

    public class PredictiveAnalysisRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string PredictionType { get; set; } = "TREND";
        public List<HistoricalDataPoint> HistoricalData { get; set; } = new();
        public int ForecastPeriods { get; set; } = 7;
    }

    public class PredictiveAnalysisResult
    {
        public List<PredictedValue> Predictions { get; set; } = new();
        public double ConfidenceInterval { get; set; }
        public string ModelUsed { get; set; } = string.Empty;
        public Dictionary<string, object> ModelMetrics { get; set; } = new();
    }

    public class PredictedValue
    {
        public DateTime Timestamp { get; set; }
        public double Value { get; set; }
        public double LowerBound { get; set; }
        public double UpperBound { get; set; }
    }

    public class NvidiaAIRequest
    {
        public string ModelName { get; set; } = string.Empty;
        public string TaskType { get; set; } = "INFERENCE";
        public Dictionary<string, object> Inputs { get; set; } = new();
        public Dictionary<string, string> Parameters { get; set; } = new();
    }

    public class NvidiaAIResponse
    {
        public bool Success { get; set; }
        public Dictionary<string, object> Outputs { get; set; } = new();
        public string ModelVersion { get; set; } = string.Empty;
        public double InferenceTimeMs { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }
}
