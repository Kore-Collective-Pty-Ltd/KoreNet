using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Expert.AIOptimization;

public interface IExpertAIService
{
    Task<IntelligentRoutingResult> OptimizePaymentRoutingAsync(PaymentRoutingRequest request, CancellationToken cancellationToken = default);
    Task<LiquidityOptimizationResult> OptimizeLiquidityAsync(LiquidityRequest request, CancellationToken cancellationToken = default);
    Task<RiskAssessmentResult> PerformAdvancedRiskAssessmentAsync(RiskAssessmentRequest request, CancellationToken cancellationToken = default);
    Task<PredictiveMaintenanceResult> PredictSystemMaintenanceAsync(string systemId, CancellationToken cancellationToken = default);
    Task<AutomatedDecisionResult> MakeIntelligentDecisionAsync(DecisionContext context, CancellationToken cancellationToken = default);
}

public interface IDeepLearningAnalyticsService
{
    Task<PatternRecognitionResult> RecognizePatternsAsync(byte[] data, string patternType, CancellationToken cancellationToken = default);
    Task<SentimentAnalysisResult> AnalyzeMarketSentimentAsync(List<string> sources, CancellationToken cancellationToken = default);
    Task<TimeSeriesForecastResult> ForecastTimeSeriesAsync(List<double> historicalData, int forecastPeriods, CancellationToken cancellationToken = default);
    Task<NaturalLanguageResult> ProcessNaturalLanguageAsync(string text, string task, CancellationToken cancellationToken = default);
}

public class PaymentRoutingRequest
{
    public string PaymentId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
    public string Destination { get; set; } = string.Empty;
    public List<string> AvailableRails { get; set; } = new();
    public Dictionary<string, double> Constraints { get; set; } = new(); // Cost, Speed, Reliability
}

public class IntelligentRoutingResult
{
    public string RecommendedRail { get; set; } = string.Empty;
    public double OptimizationScore { get; set; }
    public List<AlternativeRoute> AlternativeRoutes { get; set; } = new();
    public Dictionary<string, double> DecisionFactors { get; set; } = new();
}

public class AlternativeRoute
{
    public string Rail { get; set; } = string.Empty;
    public double Score { get; set; }
    public decimal EstimatedCost { get; set; }
    public TimeSpan EstimatedDuration { get; set; }
}

public class LiquidityRequest
{
    public string AccountId { get; set; } = string.Empty;
    public List<string> CurrencyPairs { get; set; } = new();
    public Dictionary<string, decimal> CurrentBalances { get; set; } = new();
}

public class LiquidityOptimizationResult
{
    public Dictionary<string, decimal> RecommendedBalances { get; set; } = new();
    public List<LiquidityAction> SuggestedActions { get; set; } = new();
    public double OptimizationScore { get; set; }
}

public class LiquidityAction
{
    public string ActionType { get; set; } = string.Empty; // Transfer, Exchange, Hedge
    public string FromCurrency { get; set; } = string.Empty;
    public string ToCurrency { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Reason { get; set; } = string.Empty;
}

public class RiskAssessmentRequest
{
    public string EntityId { get; set; } = string.Empty;
    public string AssessmentType { get; set; } = string.Empty;
    public Dictionary<string, object> EntityData { get; set; } = new();
}

public class RiskAssessmentResult
{
    public double RiskScore { get; set; }
    public string RiskLevel { get; set; } = string.Empty;
    public List<RiskFactor> IdentifiedRisks { get; set; } = new();
    public List<string> MitigationRecommendations { get; set; } = new();
}

public class RiskFactor
{
    public string FactorType { get; set; } = string.Empty;
    public double Impact { get; set; }
    public string Description { get; set; } = string.Empty;
}

public class PredictiveMaintenanceResult
{
    public bool MaintenanceRequired { get; set; }
    public DateTime RecommendedMaintenanceDate { get; set; }
    public List<ComponentHealth> ComponentHealths { get; set; } = new();
    public double SystemHealthScore { get; set; }
}

public class ComponentHealth
{
    public string ComponentId { get; set; } = string.Empty;
    public double HealthScore { get; set; }
    public int EstimatedDaysUntilFailure { get; set; }
}

public class DecisionContext
{
    public string DecisionType { get; set; } = string.Empty;
    public Dictionary<string, object> ContextData { get; set; } = new();
    public List<string> AvailableOptions { get; set; } = new();
}

public class AutomatedDecisionResult
{
    public string RecommendedAction { get; set; } = string.Empty;
    public double Confidence { get; set; }
    public string Reasoning { get; set; } = string.Empty;
    public Dictionary<string, double> OptionScores { get; set; } = new();
}

public class PatternRecognitionResult
{
    public List<DetectedPattern> Patterns { get; set; } = new();
    public double OverallConfidence { get; set; }
}

public class DetectedPattern
{
    public string PatternType { get; set; } = string.Empty;
    public double Confidence { get; set; }
    public Dictionary<string, object> PatternData { get; set; } = new();
}

public class SentimentAnalysisResult
{
    public double OverallSentiment { get; set; } // -1 to 1
    public Dictionary<string, double> SourceSentiments { get; set; } = new();
    public List<string> KeyTopics { get; set; } = new();
}

public class TimeSeriesForecastResult
{
    public List<double> ForecastedValues { get; set; } = new();
    public List<double> ConfidenceIntervals { get; set; } = new();
    public string ModelUsed { get; set; } = string.Empty;
    public double Accuracy { get; set; }
}

public class NaturalLanguageResult
{
    public string ProcessedText { get; set; } = string.Empty;
    public Dictionary<string, object> ExtractedEntities { get; set; } = new();
    public double ConfidenceScore { get; set; }
}
