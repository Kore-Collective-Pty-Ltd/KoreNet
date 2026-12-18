using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services.Advanced.AI;

public interface IAnomalyDetectionService
{
    Task<AnomalyDetectionResult> DetectAnomaliesAsync(TimeSeriesData data, CancellationToken cancellationToken = default);
    Task<PredictionResult> PredictTrendAsync(TimeSeriesData data, int forecastPeriods, CancellationToken cancellationToken = default);
    Task TrainModelAsync(List<TimeSeriesData> trainingData, CancellationToken cancellationToken = default);
    Task<FraudDetectionResult> DetectFraudAsync(TransactionData transaction, CancellationToken cancellationToken = default);
    Task<BehaviorAnalysisResult> AnalyzeBehaviorPatternsAsync(string userId, List<ActivityLog> activities, CancellationToken cancellationToken = default);
}

public class AnomalyDetectionResult
{
    public bool IsAnomaly { get; set; }
    public double AnomalyScore { get; set; }
    public string AnomalyType { get; set; } = string.Empty;
    public Dictionary<string, double> FeatureImportance { get; set; } = new();
    public DateTime DetectedAt { get; set; }
}

public class PredictionResult
{
    public List<double> ForecastedValues { get; set; } = new();
    public double ConfidenceInterval { get; set; }
    public string ModelType { get; set; } = string.Empty;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class TimeSeriesData
{
    public List<DataPoint> Points { get; set; } = new();
    public string MetricName { get; set; } = string.Empty;
}

public class DataPoint
{
    public DateTime Timestamp { get; set; }
    public double Value { get; set; }
    public Dictionary<string, string> Labels { get; set; } = new();
}

public class TransactionData
{
    public string TransactionId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string FromAccount { get; set; } = string.Empty;
    public string ToAccount { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class FraudDetectionResult
{
    public bool IsFraudulent { get; set; }
    public double FraudScore { get; set; }
    public List<string> RiskFactors { get; set; } = new();
    public string RecommendedAction { get; set; } = string.Empty;
}

public class ActivityLog
{
    public string ActivityId { get; set; } = string.Empty;
    public string ActivityType { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public Dictionary<string, object> Data { get; set; } = new();
}

public class BehaviorAnalysisResult
{
    public bool IsNormalBehavior { get; set; }
    public double DeviationScore { get; set; }
    public List<string> IdentifiedPatterns { get; set; } = new();
    public Dictionary<string, double> BehaviorMetrics { get; set; } = new();
}
