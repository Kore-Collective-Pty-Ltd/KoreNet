namespace KoreAI.Integration.Module.Services;

public interface IKoreAIService
{
    Task<ChatCompletionResult> GetChatCompletionAsync(ChatCompletionRequest request);
    Task<EmbeddingResult> GetEmbeddingsAsync(EmbeddingRequest request);
    Task<CompletionResult> GetCompletionAsync(CompletionRequest request);
    Task<ImageGenerationResult> GenerateImageAsync(ImageGenerationRequest request);
    Task<TranscriptionResult> TranscribeAudioAsync(TranscriptionRequest request);
    Task<TranslationResult> TranslateTextAsync(TranslationRequest request);
    Task<SummarizationResult> SummarizeTextAsync(SummarizationRequest request);
    Task<ClassificationResult> ClassifyTextAsync(ClassificationRequest request);
    Task<IEnumerable<AIModel>> GetAvailableModelsAsync();
    Task<ModelUsage> GetModelUsageAsync(string modelId, DateTime from, DateTime to);
    Task<AIServiceHealth> GetServiceHealthAsync();
    Task<bool> ConfigureModelAsync(string modelId, ModelConfiguration config);
    Task<FineTuningJob> StartFineTuningAsync(FineTuningRequest request);
    Task<FineTuningStatus> GetFineTuningStatusAsync(string jobId);
}

public record ChatCompletionRequest(
    string Model, IEnumerable<ChatMessage> Messages,
    double? Temperature, int? MaxTokens, string? SystemPrompt);

public record ChatMessage(string Role, string Content);

public record ChatCompletionResult(
    string Id, string Model, ChatMessage Response,
    int PromptTokens, int CompletionTokens, int TotalTokens,
    DateTime CreatedAt);

public record EmbeddingRequest(string Model, string[] Texts);

public record EmbeddingResult(
    string Model, IEnumerable<EmbeddingVector> Embeddings,
    int TotalTokens, DateTime CreatedAt);

public record EmbeddingVector(int Index, double[] Vector);

public record CompletionRequest(
    string Model, string Prompt, double? Temperature,
    int? MaxTokens, string[]? StopSequences);

public record CompletionResult(
    string Id, string Model, string Text,
    int PromptTokens, int CompletionTokens, DateTime CreatedAt);

public record ImageGenerationRequest(
    string Prompt, string Size, int Count, string? Style);

public record ImageGenerationResult(
    IEnumerable<GeneratedImage> Images, DateTime CreatedAt);

public record GeneratedImage(string Url, string? RevisedPrompt);

public record TranscriptionRequest(
    string AudioUrl, string? Language, string? Model);

public record TranscriptionResult(
    string Text, string Language, double Duration,
    IEnumerable<TranscriptionSegment>? Segments);

public record TranscriptionSegment(
    double Start, double End, string Text);

public record TranslationRequest(
    string Text, string SourceLanguage, string TargetLanguage);

public record TranslationResult(
    string TranslatedText, string SourceLanguage,
    string TargetLanguage, double Confidence);

public record SummarizationRequest(
    string Text, int? MaxLength, string? Style);

public record SummarizationResult(
    string Summary, int OriginalLength, int SummaryLength,
    double CompressionRatio);

public record ClassificationRequest(
    string Text, string[] Categories, string? Model);

public record ClassificationResult(
    string PredictedCategory, double Confidence,
    Dictionary<string, double> CategoryScores);

public record AIModel(
    string ModelId, string Name, string Type,
    string Provider, bool IsAvailable, int MaxTokens,
    DateTime CreatedAt);

public record ModelUsage(
    string ModelId, DateTime FromDate, DateTime ToDate,
    long TotalRequests, long TotalTokens, double AverageLatencyMs);

public record AIServiceHealth(
    string Status, int AvailableModels, double AverageLatencyMs,
    int QueuedRequests, DateTime LastCheck);

public record ModelConfiguration(
    double DefaultTemperature, int DefaultMaxTokens,
    string[] AllowedUsers, bool IsEnabled);

public record FineTuningRequest(
    string BaseModel, string TrainingDataUrl,
    string? ValidationDataUrl, Dictionary<string, object>? Hyperparameters);

public record FineTuningJob(
    string JobId, string BaseModel, string Status,
    DateTime StartedAt, string? FineTunedModel);

public record FineTuningStatus(
    string JobId, string Status, double Progress,
    DateTime StartedAt, DateTime? CompletedAt,
    Dictionary<string, double>? Metrics, string? ErrorMessage);
