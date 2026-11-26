namespace KoreAI.Integration.Module.Services;

public interface IKoreAiIntegrationService
{
    Task<ModelInferenceResultDto> RunInferenceAsync(ModelInferenceRequestDto request, CancellationToken ct = default);
    Task<FeatureStoreResultDto> GetFeaturesAsync(FeatureStoreRequestDto request, CancellationToken ct = default);
    Task<WriteFeatureResultDto> WriteFeaturesToStoreAsync(WriteFeatureRequestDto request, CancellationToken ct = default);
    Task<PipelineRunResultDto> RunPredictionPipelineAsync(PipelineRunRequestDto request, CancellationToken ct = default);
    Task<RegisterModelResultDto> RegisterModelAsync(RegisterModelRequestDto request, CancellationToken ct = default);
    Task<ModelRegistryDto> GetModelRegistryEntryAsync(string modelId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ModelRegistryDto>> ListModelsAsync(string? modelType = null, string? correlationId = null, CancellationToken ct = default);
    Task<DeployModelResultDto> DeployModelAsync(DeployModelRequestDto request, CancellationToken ct = default);
    Task<AbEvaluationResultDto> RunAbEvaluationAsync(AbEvaluationRequestDto request, CancellationToken ct = default);
    Task<ModelHealthDto> GetModelHealthAsync(string modelId, string correlationId, CancellationToken ct = default);
    Task<ExplainabilityResultDto> GetPredictionExplanationAsync(ExplainabilityRequestDto request, CancellationToken ct = default);
    Task<DataDriftResultDto> DetectDataDriftAsync(DataDriftRequestDto request, CancellationToken ct = default);
    Task<AiIntegrationMetricsDto> GetMetricsAsync(string? modelId, DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
}

public record ModelInferenceRequestDto(string ModelId, string ModelVersion, IDictionary<string, object> Features, IDictionary<string, string>? Context, string CorrelationId);
public record ModelInferenceResultDto(bool Success, string ModelId, string ModelVersion, IDictionary<string, object> Predictions, decimal ConfidenceScore, long InferenceMs, string? ErrorMessage);
public record FeatureStoreRequestDto(string EntityId, string EntityType, IReadOnlyList<string> FeatureNames, DateTime? AsOfTimestamp, string CorrelationId);
public record FeatureStoreResultDto(bool Success, string EntityId, IDictionary<string, object> Features, DateTime FeatureTimestamp, IReadOnlyList<string> MissingFeatures);
public record WriteFeatureRequestDto(string EntityId, string EntityType, IDictionary<string, object> Features, DateTime? Timestamp, string CorrelationId);
public record WriteFeatureResultDto(bool Success, string EntityId, int FeaturesWritten, DateTime WrittenAt, string? ErrorMessage);
public record PipelineRunRequestDto(string PipelineId, IDictionary<string, object> Inputs, string CorrelationId);
public record PipelineRunResultDto(bool Success, string PipelineId, string RunId, IDictionary<string, object> Outputs, long PipelineMs, string Status, string? ErrorMessage);
public record RegisterModelResultDto(bool Success, string ModelId, string ModelVersion, DateTime RegisteredAt, string? ErrorMessage);
public record RegisterModelRequestDto(string ModelName, string ModelVersion, string ModelType, string ArtifactPath, IDictionary<string, string> Metadata, string RegisteredBy, string CorrelationId);
public record ModelRegistryDto(string ModelId, string ModelName, string ModelVersion, string ModelType, string ArtifactPath, string Status, DateTime RegisteredAt, DateTime? DeployedAt, IDictionary<string, string> Metadata);
public record DeployModelRequestDto(string ModelId, string ModelVersion, string DeploymentTarget, decimal? TrafficPercentage, string OperatorId, string CorrelationId);
public record DeployModelResultDto(bool Success, string ModelId, string DeploymentId, string Status, DateTime DeployedAt, string? ErrorMessage);
public record AbEvaluationRequestDto(string ModelAId, string ModelBId, IReadOnlyList<IDictionary<string, object>> TestCases, string EvaluationMetric, string CorrelationId);
public record AbEvaluationResultDto(bool Success, string EvaluationId, string WinnerModelId, IDictionary<string, decimal> ModelMetrics, decimal StatisticalSignificance, DateTime CompletedAt);
public record ModelHealthDto(string ModelId, string Status, decimal SuccessRatePct, decimal AvgInferenceMs, int TotalRequests, int FailedRequests, DateTime HealthCheckedAt);
public record ExplainabilityRequestDto(string ModelId, string PredictionId, IDictionary<string, object> InputFeatures, string ExplanationMethod, string CorrelationId);
public record ExplainabilityResultDto(bool Success, string ModelId, string PredictionId, IDictionary<string, decimal> FeatureImportance, string TopFeature, string? Explanation);
public record DataDriftRequestDto(string ModelId, IReadOnlyList<IDictionary<string, object>> RecentData, int BaselineSampleSize, string CorrelationId);
public record DataDriftResultDto(bool Success, string ModelId, bool DriftDetected, decimal DriftScore, IReadOnlyList<FeatureDriftDto> DriftedFeatures, DateTime AnalyzedAt);
public record FeatureDriftDto(string FeatureName, decimal DriftScore, decimal BaselineMean, decimal CurrentMean, string DriftType);
public record AiIntegrationMetricsDto(string? ModelId, long TotalInferences, long FailedInferences, decimal SuccessRatePct, decimal AvgInferenceMs, decimal P99InferenceMs, int ModelCount, DateTime From, DateTime To);
