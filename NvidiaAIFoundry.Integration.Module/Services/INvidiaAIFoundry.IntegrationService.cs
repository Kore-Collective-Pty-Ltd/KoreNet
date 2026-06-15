namespace NvidiaAIFoundry.Integration.Module.Services;

public interface INvidiaAIFoundryIntegrationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Model Catalog
    Task<IEnumerable<NIMModel>> ListAvailableModelsAsync(ModelCatalogQuery query);
    Task<NIMModel> GetModelAsync(string modelId);
    Task<IEnumerable<ModelVersion>> GetModelVersionsAsync(string modelId);
    
    // NIM Deployment
    Task<DeploymentResult> DeployNIMAsync(DeployNIMRequest request);
    Task<DeploymentInfo> GetDeploymentAsync(string deploymentId);
    Task<IEnumerable<DeploymentInfo>> ListDeploymentsAsync();
    Task<bool> UpdateDeploymentAsync(string deploymentId, DeploymentUpdate update);
    Task<bool> DeleteDeploymentAsync(string deploymentId);
    Task<DeploymentStatus> GetDeploymentStatusAsync(string deploymentId);
    
    // Inference
    Task<InferenceResult> RunInferenceAsync(InferenceRequest request);
    Task<BatchInferenceResult> RunBatchInferenceAsync(BatchInferenceRequest request);
    Task<StreamingSession> StartStreamingInferenceAsync(StreamingInferenceRequest request);
    
    // LLM Operations
    Task<ChatCompletionResult> ChatCompletionAsync(ChatCompletionRequest request);
    Task<TextCompletionResult> TextCompletionAsync(TextCompletionRequest request);
    Task<EmbeddingResult> GenerateEmbeddingsAsync(EmbeddingRequest request);
    
    // Vision Operations
    Task<ImageAnalysisResult> AnalyzeImageAsync(ImageAnalysisRequest request);
    Task<ImageGenerationResult> GenerateImageAsync(ImageGenerationRequest request);
    Task<VideoAnalysisResult> AnalyzeVideoAsync(VideoAnalysisRequest request);
    
    // Speech Operations
    Task<SpeechToTextResult> TranscribeAudioAsync(SpeechToTextRequest request);
    Task<TextToSpeechResult> SynthesizeSpeechAsync(TextToSpeechRequest request);
    
    // RAG Operations
    Task<RAGResult> QueryWithRAGAsync(RAGQueryRequest request);
    Task<IndexResult> CreateVectorIndexAsync(CreateIndexRequest request);
    Task<bool> AddDocumentsToIndexAsync(string indexId, IEnumerable<DocumentInput> documents);
    Task<IEnumerable<IndexInfo>> ListIndexesAsync();
    
    // Fine-tuning
    Task<FineTuneJobResult> StartFineTuningAsync(FineTuneRequest request);
    Task<FineTuneJobStatus> GetFineTuneStatusAsync(string jobId);
    Task<bool> CancelFineTuneJobAsync(string jobId);
    Task<IEnumerable<FineTuneJobInfo>> ListFineTuneJobsAsync();
    
    // GPU Resources
    Task<GPUResourceInfo> GetGPUResourcesAsync(string deploymentId);
    Task<IEnumerable<GPUClusterInfo>> ListGPUClustersAsync();
    Task<bool> ScaleDeploymentAsync(string deploymentId, ScaleRequest request);
    
    // Metrics & Monitoring
    Task<NIMMetrics> GetMetricsAsync(MetricsRequest request);
    Task<IEnumerable<InferenceLog>> GetInferenceLogsAsync(LogQueryRequest query);
}

// Model Catalog Types
public record ModelCatalogQuery(string? Category = null, string? Task = null, string? Framework = null, int Limit = 50);
public record NIMModel(string ModelId, string Name, string Category, string Task, string Framework, string Description, IEnumerable<string> SupportedGPUs, DateTime ReleasedAt);
public record ModelVersion(string VersionId, string ModelId, string Version, long SizeBytes, DateTime ReleasedAt, bool IsLatest);

// Deployment Types
public record DeployNIMRequest(string ModelId, string? Version = null, string Name = "", int Replicas = 1, string GPUType = "A100", int GPUCount = 1, Dictionary<string, object>? Config = null);
public record DeploymentResult(bool Success, string? DeploymentId, string? Endpoint, string? ErrorMessage);
public record DeploymentInfo(string DeploymentId, string ModelId, string Name, string Endpoint, int Replicas, string GPUType, int GPUCount, string Status, DateTime CreatedAt);
public record DeploymentUpdate(int? Replicas = null, Dictionary<string, object>? Config = null);
public record DeploymentStatus(string DeploymentId, string Status, int ReadyReplicas, int TotalReplicas, double GPUUtilization, double MemoryUtilization, DateTime LastUpdated);

// Inference Types
public record InferenceRequest(string DeploymentId, Dictionary<string, object> Input, Dictionary<string, object>? Parameters = null);
public record InferenceResult(bool Success, Dictionary<string, object>? Output, long LatencyMs, string? ErrorMessage);
public record BatchInferenceRequest(string DeploymentId, IEnumerable<Dictionary<string, object>> Inputs, Dictionary<string, object>? Parameters = null);
public record BatchInferenceResult(bool Success, IEnumerable<InferenceResult> Results, long TotalLatencyMs, string? ErrorMessage);
public record StreamingInferenceRequest(string DeploymentId, Dictionary<string, object> Input, string CallbackUrl);
public record StreamingSession(bool Success, string? SessionId, string? StreamUrl, string? ErrorMessage);

// LLM Types
public record ChatCompletionRequest(string DeploymentId, IEnumerable<ChatMessage> Messages, int? MaxTokens = null, double? Temperature = null, double? TopP = null, IEnumerable<string>? StopSequences = null);
public record ChatMessage(string Role, string Content);
public record ChatCompletionResult(bool Success, string? Response, int PromptTokens, int CompletionTokens, string? FinishReason, string? ErrorMessage);
public record TextCompletionRequest(string DeploymentId, string Prompt, int? MaxTokens = null, double? Temperature = null);
public record TextCompletionResult(bool Success, string? Completion, int TokensUsed, string? ErrorMessage);
public record EmbeddingRequest(string DeploymentId, IEnumerable<string> Texts);
public record EmbeddingResult(bool Success, IEnumerable<float[]>? Embeddings, int Dimensions, string? ErrorMessage);

// Vision Types
public record ImageAnalysisRequest(string DeploymentId, byte[] ImageData, IEnumerable<string>? Tasks = null);
public record ImageAnalysisResult(bool Success, Dictionary<string, object>? Analysis, IEnumerable<DetectedObject>? Objects, string? Caption, string? ErrorMessage);
public record DetectedObject(string Label, double Confidence, BoundingBox BoundingBox);
public record BoundingBox(int X, int Y, int Width, int Height);
public record ImageGenerationRequest(string DeploymentId, string Prompt, int Width = 512, int Height = 512, int NumImages = 1, string? NegativePrompt = null);
public record ImageGenerationResult(bool Success, IEnumerable<GeneratedImage>? Images, string? ErrorMessage);
public record GeneratedImage(byte[] ImageData, string Format, int Width, int Height);
public record VideoAnalysisRequest(string DeploymentId, byte[] VideoData, IEnumerable<string>? Tasks = null, int? SampleRate = null);
public record VideoAnalysisResult(bool Success, IEnumerable<VideoFrame>? Frames, string? Summary, string? ErrorMessage);
public record VideoFrame(int FrameNumber, double Timestamp, Dictionary<string, object> Analysis);

// Speech Types
public record SpeechToTextRequest(string DeploymentId, byte[] AudioData, string? Language = null, bool? EnableTimestamps = null);
public record SpeechToTextResult(bool Success, string? Transcript, IEnumerable<TranscriptSegment>? Segments, string? DetectedLanguage, string? ErrorMessage);
public record TranscriptSegment(string Text, double StartTime, double EndTime, double Confidence);
public record TextToSpeechRequest(string DeploymentId, string Text, string? Voice = null, string? Language = null, double? Speed = null);
public record TextToSpeechResult(bool Success, byte[]? AudioData, string? Format, double? DurationSeconds, string? ErrorMessage);

// RAG Types
public record RAGQueryRequest(string DeploymentId, string IndexId, string Query, int TopK = 5, double? MinScore = null);
public record RAGResult(bool Success, string? Answer, IEnumerable<RetrievedDocument>? Sources, string? ErrorMessage);
public record RetrievedDocument(string DocumentId, string Content, double Score, Dictionary<string, object>? Metadata);
public record CreateIndexRequest(string Name, int Dimensions, string DistanceMetric = "cosine", Dictionary<string, object>? Config = null);
public record IndexResult(bool Success, string? IndexId, string? ErrorMessage);
public record DocumentInput(string DocumentId, string Content, float[]? Embedding = null, Dictionary<string, object>? Metadata = null);
public record IndexInfo(string IndexId, string Name, int Dimensions, string DistanceMetric, long DocumentCount, DateTime CreatedAt);

// Fine-tuning Types
public record FineTuneRequest(string BaseModelId, string DatasetId, Dictionary<string, object>? Hyperparameters = null, string? OutputModelName = null);
public record FineTuneJobResult(bool Success, string? JobId, string? ErrorMessage);
public record FineTuneJobStatus(string JobId, string Status, double? Progress, Dictionary<string, double>? Metrics, DateTime StartedAt, DateTime? CompletedAt, string? OutputModelId);
public record FineTuneJobInfo(string JobId, string BaseModelId, string Status, DateTime CreatedAt);

// GPU Types
public record GPUResourceInfo(string DeploymentId, IEnumerable<GPUInfo> GPUs, double TotalUtilization, double TotalMemoryUsedGB, double TotalMemoryGB);
public record GPUInfo(string GPUId, string Type, double Utilization, double MemoryUsedGB, double MemoryGB, double Temperature);
public record GPUClusterInfo(string ClusterId, string Name, string Region, int TotalGPUs, int AvailableGPUs, IEnumerable<string> GPUTypes);
public record ScaleRequest(int Replicas, string? GPUType = null, int? GPUCount = null);

// Metrics Types
public record MetricsRequest(string? DeploymentId = null, DateTime? From = null, DateTime? To = null, string Granularity = "PT1H");
public record NIMMetrics(long TotalRequests, long SuccessfulRequests, long FailedRequests, double AvgLatencyMs, double P99LatencyMs, double AvgGPUUtilization, DateTime From, DateTime To);
public record LogQueryRequest(string? DeploymentId = null, DateTime? From = null, DateTime? To = null, string? Level = null, int Limit = 100);
public record InferenceLog(string LogId, string DeploymentId, string RequestId, string Level, string Message, long LatencyMs, DateTime Timestamp);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveDeployments, int AvailableGPUs);
