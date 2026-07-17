using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IAIPersonasClient
    {
        Task<AIPersonasDashboard> GetDashboardAsync(CancellationToken ct = default);
        Task<List<AIPersona>> GetPersonasAsync(CancellationToken ct = default);
        Task<AIPersona> GetPersonaAsync(string personaId, CancellationToken ct = default);
        Task<AIPersonaResult> ActivatePersonaAsync(string personaId, CancellationToken ct = default);
        Task<AIPersonaResult> DeactivatePersonaAsync(string personaId, CancellationToken ct = default);
        Task<AIPersonaResult> UpdatePersonaConfigAsync(string personaId, PersonaConfigUpdate config, CancellationToken ct = default);
        Task<AIAnalysisResult> RequestAnalysisAsync(AIAnalysisRequest request, CancellationToken ct = default);
        Task<AIAnalysisResult> GetAnalysisResultAsync(string analysisId, CancellationToken ct = default);
        Task<List<AIAnalysisResult>> GetAnalysisHistoryAsync(AnalysisHistoryQuery query, CancellationToken ct = default);
        Task<FraudDetectionResult> RunFraudDetectionAsync(FraudDetectionRequest request, CancellationToken ct = default);
        Task<RiskAssessmentResult> RunRiskAssessmentAsync(RiskAssessmentRequest request, CancellationToken ct = default);
        Task<AnomalyDetectionResult> RunAnomalyDetectionAsync(AnomalyDetectionRequest request, CancellationToken ct = default);
        Task<AIModelMetrics> GetModelMetricsAsync(string personaId, CancellationToken ct = default);
    }

    public class AIPersonasDashboard
    {
        public int TotalPersonas { get; set; }
        public int ActivePersonas { get; set; }
        public int AnalysesToday { get; set; }
        public int AlertsGenerated { get; set; }
        public List<AIPersona> Personas { get; set; } = new();
        public List<AIAnalysisResult> RecentAnalyses { get; set; } = new();
        public AISystemMetrics SystemMetrics { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class AISystemMetrics
    {
        public double AverageResponseTime { get; set; }
        public double AccuracyRate { get; set; }
        public int TotalPredictions { get; set; }
        public int CorrectPredictions { get; set; }
        public double FalsePositiveRate { get; set; }
        public double FalseNegativeRate { get; set; }
    }

    public class AIPersona
    {
        public string PersonaId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string PersonaType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<string> Capabilities { get; set; } = new();
        public PersonaConfig Config { get; set; } = new();
        public AIModelMetrics Metrics { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime? LastActiveAt { get; set; }
    }

    public class PersonaConfig
    {
        public double ConfidenceThreshold { get; set; }
        public double AlertThreshold { get; set; }
        public int MaxConcurrentAnalyses { get; set; }
        public TimeSpan AnalysisTimeout { get; set; }
        public Dictionary<string, object> ModelParameters { get; set; } = new();
        public List<string> EnabledFeatures { get; set; } = new();
    }

    public class PersonaConfigUpdate
    {
        public double? ConfidenceThreshold { get; set; }
        public double? AlertThreshold { get; set; }
        public int? MaxConcurrentAnalyses { get; set; }
        public TimeSpan? AnalysisTimeout { get; set; }
        public Dictionary<string, object>? ModelParameters { get; set; }
        public List<string>? EnabledFeatures { get; set; }
    }

    public class AIPersonaResult
    {
        public bool Success { get; set; }
        public string PersonaId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class AIAnalysisRequest
    {
        public string PersonaId { get; set; } = string.Empty;
        public string AnalysisType { get; set; } = string.Empty;
        public string TargetEntityId { get; set; } = string.Empty;
        public string TargetEntityType { get; set; } = string.Empty;
        public Dictionary<string, object> InputData { get; set; } = new();
        public int Priority { get; set; } = 5;
        public bool WaitForResult { get; set; } = false;
    }

    public class AIAnalysisResult
    {
        public string AnalysisId { get; set; } = string.Empty;
        public string PersonaId { get; set; } = string.Empty;
        public string AnalysisType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double ConfidenceScore { get; set; }
        public string Conclusion { get; set; } = string.Empty;
        public List<AnalysisFinding> Findings { get; set; } = new();
        public List<string> Recommendations { get; set; } = new();
        public DateTime RequestedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan ProcessingTime { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class AnalysisFinding
    {
        public string FindingType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public double Confidence { get; set; }
        public Dictionary<string, object> Details { get; set; } = new();
    }

    public class AnalysisHistoryQuery
    {
        public string? PersonaId { get; set; }
        public string? AnalysisType { get; set; }
        public string? TargetEntityId { get; set; }
        public string? Status { get; set; }
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class FraudDetectionRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public Dictionary<string, object> TransactionMetadata { get; set; } = new();
    }

    public class FraudDetectionResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public bool IsFraudulent { get; set; }
        public double FraudScore { get; set; }
        public string RiskLevel { get; set; } = string.Empty;
        public List<FraudIndicator> Indicators { get; set; } = new();
        public string Recommendation { get; set; } = string.Empty;
        public DateTime AnalyzedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class FraudIndicator
    {
        public string IndicatorType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public double Weight { get; set; }
        public double Score { get; set; }
    }

    public class RiskAssessmentRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string AssessmentType { get; set; } = string.Empty;
        public Dictionary<string, object> EntityData { get; set; } = new();
    }

    public class RiskAssessmentResult
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public double RiskScore { get; set; }
        public string RiskLevel { get; set; } = string.Empty;
        public List<RiskFactor> RiskFactors { get; set; } = new();
        public List<string> Recommendations { get; set; } = new();
        public DateTime AssessedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class RiskFactor
    {
        public string FactorType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public double Impact { get; set; }
        public string Severity { get; set; } = string.Empty;
    }

    public class AnomalyDetectionRequest
    {
        public string DataSource { get; set; } = string.Empty;
        public string MetricType { get; set; } = string.Empty;
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public double SensitivityLevel { get; set; } = 0.5;
    }

    public class AnomalyDetectionResult
    {
        public bool Success { get; set; }
        public List<DetectedAnomaly> Anomalies { get; set; } = new();
        public int TotalDataPoints { get; set; }
        public int AnomalousDataPoints { get; set; }
        public double AnomalyRate { get; set; }
        public DateTime AnalyzedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class DetectedAnomaly
    {
        public DateTime Timestamp { get; set; }
        public string AnomalyType { get; set; } = string.Empty;
        public double ExpectedValue { get; set; }
        public double ActualValue { get; set; }
        public double DeviationScore { get; set; }
        public string Severity { get; set; } = string.Empty;
    }

    public class AIModelMetrics
    {
        public string PersonaId { get; set; } = string.Empty;
        public int TotalPredictions { get; set; }
        public double Accuracy { get; set; }
        public double Precision { get; set; }
        public double Recall { get; set; }
        public double F1Score { get; set; }
        public double AverageLatency { get; set; }
        public DateTime LastTrainedAt { get; set; }
        public string ModelVersion { get; set; } = string.Empty;
    }
}
