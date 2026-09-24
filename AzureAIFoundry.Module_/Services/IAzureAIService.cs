namespace AzureAIFoundry.Module.Services;

public interface IAzureAIService
{
    Task<FraudDetectionResult> DetectFraudAsync(FraudDetectionRequest request);
    Task<AnomalyDetectionResult> DetectAnomaliesAsync(AnomalyDetectionRequest request);
    Task<RiskAssessmentResult> AssessRiskAsync(RiskAssessmentRequest request);
    Task<TransactionClassificationResult> ClassifyTransactionAsync(TransactionClassificationRequest request);
    Task<SentimentAnalysisResult> AnalyzeSentimentAsync(SentimentAnalysisRequest request);
    Task<EntityExtractionResult> ExtractEntitiesAsync(EntityExtractionRequest request);
    Task<DocumentAnalysisResult> AnalyzeDocumentAsync(DocumentAnalysisRequest request);
    Task<PredictionResult> PredictAsync(PredictionRequest request);
    Task<ModelInfo> GetModelInfoAsync(string modelId);
    Task<IEnumerable<ModelInfo>> GetAvailableModelsAsync();
    Task<TrainingJobResult> StartTrainingJobAsync(TrainingJobRequest request);
    Task<TrainingJobStatus> GetTrainingJobStatusAsync(string jobId);
    Task<AIServiceHealth> GetServiceHealthAsync();
    Task<UsageMetrics> GetUsageMetricsAsync(DateTime from, DateTime to);
}

public record FraudDetectionRequest(
    string TransactionId, decimal Amount, string Currency,
    string OriginatorId, string BeneficiaryId,
    string TransactionType, Dictionary<string, object>? Features);

public record FraudDetectionResult(
    string TransactionId, bool IsFraudulent, double FraudScore,
    string RiskLevel, string[] RiskFactors, string Recommendation,
    DateTime AnalyzedAt, string ModelVersion);

public record AnomalyDetectionRequest(
    string EntityId, string EntityType, Dictionary<string, double> Metrics,
    DateTime Timestamp);

public record AnomalyDetectionResult(
    string EntityId, bool IsAnomaly, double AnomalyScore,
    string[] AnomalousFeatures, string Explanation, DateTime AnalyzedAt);

public record RiskAssessmentRequest(
    string EntityId, string EntityType, string CountryCode,
    decimal TransactionVolume, int TransactionCount,
    Dictionary<string, object>? AdditionalFactors);

public record RiskAssessmentResult(
    string EntityId, string RiskLevel, double RiskScore,
    Dictionary<string, double> RiskFactors, string[] Recommendations,
    DateTime AssessedAt);

public record TransactionClassificationRequest(
    string TransactionId, decimal Amount, string Currency,
    string Description, string OriginatorName, string BeneficiaryName);

public record TransactionClassificationResult(
    string TransactionId, string Category, string SubCategory,
    double Confidence, string[] AlternativeCategories, DateTime ClassifiedAt);

public record SentimentAnalysisRequest(string Text, string? Language);

public record SentimentAnalysisResult(
    string Sentiment, double PositiveScore, double NeutralScore,
    double NegativeScore, string[] KeyPhrases, DateTime AnalyzedAt);

public record EntityExtractionRequest(string Text, string[] EntityTypes);

public record EntityExtractionResult(
    IEnumerable<ExtractedEntity> Entities, DateTime ExtractedAt);

public record ExtractedEntity(
    string Text, string Type, double Confidence,
    int StartIndex, int EndIndex);

public record DocumentAnalysisRequest(
    string DocumentUrl, string DocumentType, string[] FieldsToExtract);

public record DocumentAnalysisResult(
    Dictionary<string, ExtractedField> Fields, double OverallConfidence,
    string DocumentType, DateTime AnalyzedAt);

public record ExtractedField(string Value, double Confidence, string? BoundingBox);

public record PredictionRequest(
    string ModelId, Dictionary<string, object> Features);

public record PredictionResult(
    string ModelId, object Prediction, double Confidence,
    Dictionary<string, double>? FeatureImportance, DateTime PredictedAt);

public record ModelInfo(
    string ModelId, string Name, string Type, string Version,
    DateTime CreatedAt, DateTime? LastTrainedAt, double? Accuracy,
    string Status);

public record TrainingJobRequest(
    string ModelId, string DatasetUrl, Dictionary<string, object>? Hyperparameters);

public record TrainingJobResult(
    string JobId, string ModelId, string Status, DateTime StartedAt);

public record TrainingJobStatus(
    string JobId, string Status, double Progress,
    DateTime StartedAt, DateTime? CompletedAt, string? ErrorMessage,
    Dictionary<string, double>? Metrics);

public record AIServiceHealth(
    string Status, int AvailableModels, int ActiveJobs,
    double AverageLatencyMs, DateTime LastCheck);

public record UsageMetrics(
    DateTime FromDate, DateTime ToDate,
    long TotalRequests, long SuccessfulRequests, long FailedRequests,
    Dictionary<string, long> RequestsByModel, double AverageLatencyMs);
