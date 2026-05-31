namespace AfricanAI.Engine.Services;

public interface IAfricanAiEngineService
{
    Task<LanguageModelInferenceResultDto> RunInferenceAsync(LanguageModelInferenceRequestDto request, CancellationToken ct = default);
    Task<DialectDetectionResultDto> DetectDialectAsync(DialectDetectionRequestDto request, CancellationToken ct = default);
    Task<TranslationResultDto> TranslateAsync(TranslationRequestDto request, CancellationToken ct = default);
    Task<KycAiResultDto> RunKycAiCheckAsync(KycAiRequestDto request, CancellationToken ct = default);
    Task<FraudScoreResultDto> ScoreFraudAsync(FraudScoreRequestDto request, CancellationToken ct = default);
    Task<RouteOptimisationResultDto> OptimiseRouteAsync(RouteOptimisationRequestDto request, CancellationToken ct = default);
    Task<PredictiveAnalyticsResultDto> RunPredictiveAnalyticsAsync(PredictiveAnalyticsRequestDto request, CancellationToken ct = default);
    Task<SentimentResultDto> AnalyseSentimentAsync(SentimentRequestDto request, CancellationToken ct = default);
    Task<EntityExtractionResultDto> ExtractEntitiesAsync(EntityExtractionRequestDto request, CancellationToken ct = default);
    Task<AnomalyDetectionResultDto> DetectAnomalyAsync(AnomalyDetectionRequestDto request, CancellationToken ct = default);
    Task<ModelMetricsDto> GetModelMetricsAsync(string modelId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<AvailableModelDto>> ListModelsAsync(string? language = null, string? correlationId = null, CancellationToken ct = default);
    Task<BatchInferenceResultDto> RunBatchInferenceAsync(BatchInferenceRequestDto request, CancellationToken ct = default);
    Task<AfricanAiHealthDto> GetEngineHealthAsync(string correlationId, CancellationToken ct = default);
}

public record LanguageModelInferenceRequestDto(string ModelId, string Prompt, string Language, IDictionary<string, object>? Parameters, string CorrelationId);
public record LanguageModelInferenceResultDto(bool Success, string Response, string ModelId, decimal ConfidenceScore, int TokensUsed, long LatencyMs, string? ErrorMessage);
public record DialectDetectionRequestDto(string Text, string? HintLanguage, string CorrelationId);
public record DialectDetectionResultDto(bool Success, string DetectedLanguage, string DetectedDialect, decimal Confidence, IReadOnlyList<string> AlternativeDialects);
public record TranslationRequestDto(string Text, string SourceLanguage, string TargetLanguage, bool PreserveFormatting, string CorrelationId);
public record TranslationResultDto(bool Success, string TranslatedText, string SourceLanguage, string TargetLanguage, decimal QualityScore);
public record KycAiRequestDto(string CustomerId, string DocumentType, string DocumentBase64, string? SelfieBase64, string CorrelationId);
public record KycAiResultDto(bool Success, string CustomerId, string VerificationStatus, decimal MatchScore, IReadOnlyList<string> Flags, string? RejectionReason);
public record FraudScoreRequestDto(string TransactionId, string AccountId, decimal Amount, string Currency, string MerchantId, string DeviceFingerprint, IDictionary<string, string> Context, string CorrelationId);
public record FraudScoreResultDto(bool Success, string TransactionId, decimal FraudScore, string RiskLevel, IReadOnlyList<string> TriggeredRules, string RecommendedAction);
public record RouteOptimisationRequestDto(string SourceCorridorId, string DestinationCorridorId, decimal Amount, string Currency, string[] PreferredRails, string CorrelationId);
public record RouteOptimisationResultDto(bool Success, string OptimalRail, string RoutePath, decimal EstimatedFee, int EstimatedSettlementMs, decimal SuccessProbability);
public record PredictiveAnalyticsRequestDto(string MetricType, string EntityId, int ForecastHours, string CorrelationId);
public record PredictiveAnalyticsResultDto(bool Success, string MetricType, string EntityId, IReadOnlyList<ForecastPointDto> Forecast, decimal ModelAccuracy);
public record ForecastPointDto(DateTime Timestamp, decimal PredictedValue, decimal LowerBound, decimal UpperBound);
public record SentimentRequestDto(string Text, string Language, string CorrelationId);
public record SentimentResultDto(bool Success, string Sentiment, decimal Score, IDictionary<string, decimal> EmotionScores);
public record EntityExtractionRequestDto(string Text, string Language, IReadOnlyList<string> EntityTypes, string CorrelationId);
public record EntityExtractionResultDto(bool Success, IReadOnlyList<ExtractedEntityDto> Entities);
public record ExtractedEntityDto(string Type, string Value, decimal Confidence, int StartIndex, int EndIndex);
public record AnomalyDetectionRequestDto(string MetricName, IReadOnlyList<TimeseriesPointDto> DataPoints, string CorrelationId);
public record TimeseriesPointDto(DateTime Timestamp, decimal Value);
public record AnomalyDetectionResultDto(bool Success, IReadOnlyList<AnomalyDto> Anomalies, decimal AnomalyScore);
public record AnomalyDto(DateTime Timestamp, decimal Value, decimal ExpectedValue, decimal Deviation, string Severity);
public record ModelMetricsDto(string ModelId, decimal Accuracy, decimal Latency50th, decimal Latency95th, decimal Latency99th, int RequestCount, DateTime LastUpdated);
public record AvailableModelDto(string ModelId, string Name, IReadOnlyList<string> SupportedLanguages, IReadOnlyList<string> Capabilities, bool IsAvailable);
public record BatchInferenceRequestDto(IReadOnlyList<LanguageModelInferenceRequestDto> Requests, string CorrelationId);
public record BatchInferenceResultDto(bool Success, IReadOnlyList<LanguageModelInferenceResultDto> Results, int TotalRequests, int SuccessCount, int FailCount);
public record AfricanAiHealthDto(string Status, IReadOnlyList<string> LoadedModels, decimal CpuUsagePct, decimal GpuUsagePct, long TotalInferences, DateTime HealthCheckedAt);
