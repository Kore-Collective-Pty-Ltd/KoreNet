namespace KoreAI.Integration.Module.Services;

public interface IKoreAIIntegrationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Model Management
    Task<IEnumerable<ModelInfo>> ListModelsAsync();
    Task<ModelInfo> GetModelAsync(string modelId);
    Task<ModelDeployResult> DeployModelAsync(DeployModelRequest request);
    Task<bool> UndeployModelAsync(string modelId);
    Task<ModelStatus> GetModelStatusAsync(string modelId);
    
    // Inference
    Task<InferenceResult> RunInferenceAsync(InferenceRequest request);
    Task<BatchInferenceResult> RunBatchInferenceAsync(BatchInferenceRequest request);
    Task<StreamingInferenceResult> StartStreamingInferenceAsync(StreamingInferenceRequest request);
    
    // Text Generation
    Task<TextGenerationResult> GenerateTextAsync(TextGenerationRequest request);
    Task<IntegrationCompletionResult> CompleteTextAsync(IntegrationCompletionRequest request);
    Task<IntegrationSummarizationResult> SummarizeTextAsync(IntegrationSummarizationRequest request);
    
    // Embeddings
    Task<IntegrationEmbeddingResult> GenerateEmbeddingsAsync(IntegrationEmbeddingRequest request);
    Task<SimilarityResult> ComputeSimilarityAsync(SimilarityRequest request);
    Task<SemanticSearchResult> SemanticSearchAsync(SemanticSearchRequest request);
    
    // Classification
    Task<IntegrationClassificationResult> ClassifyAsync(IntegrationClassificationRequest request);
    Task<SentimentResult> AnalyzeSentimentAsync(SentimentRequest request);
    Task<EntityExtractionResult> ExtractEntitiesAsync(EntityExtractionRequest request);
    
    // Financial AI
    Task<FraudDetectionResult> DetectFraudAsync(FraudDetectionRequest request);
    Task<RiskAssessmentResult> AssessRiskAsync(RiskAssessmentRequest request);
    Task<TransactionAnalysisResult> AnalyzeTransactionAsync(TransactionAnalysisRequest request);
    Task<AnomalyDetectionResult> DetectAnomaliesAsync(AnomalyDetectionRequest request);
    
    // Document Processing
    Task<DocumentAnalysisResult> AnalyzeDocumentAsync(DocumentAnalysisRequest request);
    Task<OCRResult> ExtractTextFromImageAsync(OCRRequest request);
    Task<DocumentClassificationResult> ClassifyDocumentAsync(DocumentClassificationRequest request);
    
    // Training & Fine-tuning
    Task<TrainingJobResult> StartTrainingJobAsync(TrainingJobRequest request);
    Task<TrainingJobStatus> GetTrainingJobStatusAsync(string jobId);
    Task<bool> CancelTrainingJobAsync(string jobId);
    Task<IEnumerable<TrainingJobInfo>> ListTrainingJobsAsync();
    
    // Usage & Metrics
    Task<UsageMetrics> GetUsageMetricsAsync(UsageMetricsRequest request);
    Task<ModelMetrics> GetModelMetricsAsync(string modelId, DateTime from, DateTime to);
}

// Model Types
public record ModelInfo(string ModelId, string Name, string Type, string Version, string Status, IEnumerable<string> Capabilities, DateTime DeployedAt);
public record DeployModelRequest(string ModelName, string Version, Dictionary<string, object>? Config = null, int? Replicas = null);
public record ModelDeployResult(bool Success, string? ModelId, string? Endpoint, string? ErrorMessage);
public record ModelStatus(string ModelId, string Status, int Replicas, double AvgLatencyMs, long RequestsPerMinute, DateTime LastUpdated);

// Inference Types
public record InferenceRequest(string ModelId, Dictionary<string, object> Input, Dictionary<string, object>? Parameters = null);
public record InferenceResult(bool Success, Dictionary<string, object>? Output, double? Confidence, long LatencyMs, string? ErrorMessage);
public record BatchInferenceRequest(string ModelId, IEnumerable<Dictionary<string, object>> Inputs, Dictionary<string, object>? Parameters = null);
public record BatchInferenceResult(bool Success, IEnumerable<InferenceResult> Results, long TotalLatencyMs, string? ErrorMessage);
public record StreamingInferenceRequest(string ModelId, Dictionary<string, object> Input, string CallbackUrl);
public record StreamingInferenceResult(bool Success, string? StreamId, string? ErrorMessage);

// Text Generation Types
public record TextGenerationRequest(string ModelId, string Prompt, int? MaxTokens = null, double? Temperature = null, double? TopP = null, IEnumerable<string>? StopSequences = null);
public record TextGenerationResult(bool Success, string? GeneratedText, int TokensUsed, string? ErrorMessage);
public record IntegrationCompletionRequest(string ModelId, string Text, int? MaxTokens = null, double? Temperature = null);
public record IntegrationCompletionResult(bool Success, string? Completion, int TokensUsed, string? ErrorMessage);
public record IntegrationSummarizationRequest(string ModelId, string Text, int? MaxLength = null, string? Style = null);
public record IntegrationSummarizationResult(bool Success, string? Summary, string? ErrorMessage);

// Embedding Types
public record IntegrationEmbeddingRequest(string ModelId, IEnumerable<string> Texts);
public record IntegrationEmbeddingResult(bool Success, IEnumerable<float[]>? Embeddings, int Dimensions, string? ErrorMessage);
public record SimilarityRequest(string ModelId, string Text1, string Text2);
public record SimilarityResult(bool Success, double? Score, string? ErrorMessage);
public record SemanticSearchRequest(string ModelId, string Query, IEnumerable<string> Documents, int TopK = 10);
public record SemanticSearchResult(bool Success, IEnumerable<SearchMatch> Matches, string? ErrorMessage);
public record SearchMatch(int Index, string Document, double Score);

// Classification Types
public record IntegrationClassificationRequest(string ModelId, string Text, IEnumerable<string>? Labels = null);
public record IntegrationClassificationResult(bool Success, string? PredictedLabel, double? Confidence, IEnumerable<LabelScore>? AllScores, string? ErrorMessage);
public record LabelScore(string Label, double Score);
public record SentimentRequest(string ModelId, string Text);
public record SentimentResult(bool Success, string? Sentiment, double? Score, Dictionary<string, double>? Breakdown, string? ErrorMessage);
public record EntityExtractionRequest(string ModelId, string Text, IEnumerable<string>? EntityTypes = null);
public record EntityExtractionResult(bool Success, IEnumerable<ExtractedEntity>? Entities, string? ErrorMessage);
public record ExtractedEntity(string Text, string Type, int StartIndex, int EndIndex, double Confidence);

// Financial AI Types
public record FraudDetectionRequest(string TransactionId, decimal Amount, string Currency, string SourceAccount, string DestinationAccount, Dictionary<string, object>? Features = null);
public record FraudDetectionResult(bool Success, bool? IsFraudulent, double? FraudScore, IEnumerable<string>? RiskFactors, string? ErrorMessage);
public record RiskAssessmentRequest(string EntityId, string EntityType, Dictionary<string, object> Data);
public record RiskAssessmentResult(bool Success, string? RiskLevel, double? RiskScore, IEnumerable<RiskFactor>? Factors, string? ErrorMessage);
public record RiskFactor(string Name, double Weight, string Description);
public record TransactionAnalysisRequest(string TransactionId, Dictionary<string, object> TransactionData);
public record TransactionAnalysisResult(bool Success, IEnumerable<string>? Patterns, IEnumerable<string>? Anomalies, Dictionary<string, object>? Insights, string? ErrorMessage);
public record AnomalyDetectionRequest(string ModelId, IEnumerable<Dictionary<string, object>> DataPoints, double? Threshold = null);
public record AnomalyDetectionResult(bool Success, IEnumerable<AnomalyInfo>? Anomalies, string? ErrorMessage);
public record AnomalyInfo(int Index, double Score, IEnumerable<string> Features);

// Document Types
public record DocumentAnalysisRequest(string ModelId, byte[] DocumentData, string DocumentType);
public record DocumentAnalysisResult(bool Success, Dictionary<string, object>? ExtractedData, IEnumerable<string>? DetectedFields, string? ErrorMessage);
public record OCRRequest(byte[] ImageData, string? Language = null);
public record OCRResult(bool Success, string? ExtractedText, double? Confidence, string? ErrorMessage);
public record DocumentClassificationRequest(string ModelId, byte[] DocumentData);
public record DocumentClassificationResult(bool Success, string? DocumentType, double? Confidence, string? ErrorMessage);

// Training Types
public record TrainingJobRequest(string BaseModelId, string DatasetId, Dictionary<string, object>? Hyperparameters = null, string? OutputModelName = null);
public record TrainingJobResult(bool Success, string? JobId, string? ErrorMessage);
public record TrainingJobStatus(string JobId, string Status, double? Progress, Dictionary<string, double>? Metrics, DateTime StartedAt, DateTime? CompletedAt);
public record TrainingJobInfo(string JobId, string BaseModelId, string Status, DateTime CreatedAt);

// Metrics Types
public record UsageMetricsRequest(DateTime From, DateTime To, string? ModelId = null);
public record UsageMetrics(long TotalRequests, long TotalTokens, double AvgLatencyMs, Dictionary<string, long> ByModel, DateTime From, DateTime To);
public record ModelMetrics(string ModelId, long Requests, long Tokens, double AvgLatencyMs, double ErrorRate, DateTime From, DateTime To);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int DeployedModels, long RequestsToday);
