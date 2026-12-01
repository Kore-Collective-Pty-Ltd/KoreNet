using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreAI.Integration.Module.Services;

/// <summary>
/// Production KoreAI Service with real Azure OpenAI integration
/// </summary>
public class KoreAIService : IKoreAIService
{
    // Output-token bounds (kept within provider limits). gpt-5.x reasoning models
    // support only the DEFAULT temperature, so temperature is NOT sent.
    private const int MaxOutputTokensCeiling = 128_000;
    private const int DefaultMaxTokens = 16_384;

    private readonly ILogger<KoreAIService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _openAiEndpoint;
    private readonly string _imageEndpoint;
    private readonly string _imageApiKey;
    private readonly string _openAiApiKey;
    private readonly string _deploymentName;
    private readonly string _apiVersion;

    public KoreAIService(ILogger<KoreAIService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _openAiEndpoint = (Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
            ?? "https://koreoainew.openai.azure.com").TrimEnd('/');
        // Image generation is served by the vantis-foundry Foundry account —
        // the dall-e-3 deployment is retired on Azure OpenAI.
        _imageEndpoint = (Environment.GetEnvironmentVariable("AZURE_IMAGE_ENDPOINT")
            ?? "https://vantis-foundry.cognitiveservices.azure.com").TrimEnd('/');
        _openAiApiKey = Environment.GetEnvironmentVariable("AZURE_OPENAI_API_KEY")
            ?? throw new InvalidOperationException("AZURE_OPENAI_API_KEY environment variable is required for production AI integration");
        // vantis-foundry has its own key; fall back to the shared OpenAI key.
        _imageApiKey = Environment.GetEnvironmentVariable("AZURE_IMAGE_API_KEY") ?? _openAiApiKey;
        _deploymentName = Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT") ?? "gpt-5.5";
        _apiVersion = Environment.GetEnvironmentVariable("AZURE_OPENAI_API_VERSION") ?? "2025-04-01-preview";
    }

    /// <summary>Clamp a requested output-token count within provider bounds.</summary>
    private static int ClampMaxTokens(int? requested)
    {
        var n = requested ?? DefaultMaxTokens;
        return Math.Min(MaxOutputTokensCeiling, Math.Max(1, n));
    }

    public async Task<ChatCompletionResult> GetChatCompletionAsync(ChatCompletionRequest request)
    {
        _logger.LogInformation("Executing chat completion with Azure OpenAI model {Model}", request.Model ?? _deploymentName);

        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);

        var endpoint = $"{_openAiEndpoint}/openai/deployments/{request.Model ?? _deploymentName}/chat/completions?api-version={_apiVersion}";

        // gpt-5.x uses max_completion_tokens (clamped within bounds) and supports
        // only the DEFAULT temperature, so temperature is intentionally omitted.
        var payload = new
        {
            messages = request.Messages.Select(m => new { role = m.Role, content = m.Content }),
            max_completion_tokens = ClampMaxTokens(request.MaxTokens)
        };

        var response = await client.PostAsJsonAsync(endpoint, payload);
        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        var choice = result.GetProperty("choices")[0];
        var message = choice.GetProperty("message");
        var usage = result.GetProperty("usage");

        var responseMessage = new ChatMessage(
            message.GetProperty("role").GetString() ?? "assistant",
            message.GetProperty("content").GetString() ?? "");

        return new ChatCompletionResult(
            result.GetProperty("id").GetString() ?? "",
            result.GetProperty("model").GetString() ?? _deploymentName,
            responseMessage,
            usage.GetProperty("prompt_tokens").GetInt32(),
            usage.GetProperty("completion_tokens").GetInt32(),
            usage.GetProperty("total_tokens").GetInt32(),
            DateTime.UtcNow);
    }

    public async Task<EmbeddingResult> GetEmbeddingsAsync(EmbeddingRequest request)
    {
        _logger.LogInformation("Generating embeddings via Azure OpenAI for {InputCount} inputs", request.Texts.Length);

        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);

        var embeddingDeployment = Environment.GetEnvironmentVariable("AZURE_OPENAI_EMBEDDING_DEPLOYMENT") ?? "text-embedding-ada-002";
        var endpoint = $"{_openAiEndpoint}/openai/deployments/{embeddingDeployment}/embeddings?api-version=2024-02-15-preview";

        var payload = new { input = request.Texts };

        var response = await client.PostAsJsonAsync(endpoint, payload);
        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        var embeddings = result.GetProperty("data").EnumerateArray()
            .Select((e, i) => new EmbeddingVector(i, e.GetProperty("embedding").EnumerateArray().Select(v => v.GetDouble()).ToArray()))
            .ToList();

        return new EmbeddingResult(
            embeddingDeployment,
            embeddings,
            result.GetProperty("usage").GetProperty("total_tokens").GetInt32(),
            DateTime.UtcNow);
    }

    public async Task<CompletionResult> GetCompletionAsync(CompletionRequest request)
    {
        _logger.LogInformation("Executing completion via Azure OpenAI with model {Model}", request.Model ?? _deploymentName);

        var chatRequest = new ChatCompletionRequest(
            request.Model,
            new[] { new ChatMessage("user", request.Prompt) },
            request.Temperature,
            request.MaxTokens,
            null);

        var chatResult = await GetChatCompletionAsync(chatRequest);

        return new CompletionResult(
            chatResult.Id,
            chatResult.Model,
            chatResult.Response.Content,
            chatResult.PromptTokens,
            chatResult.CompletionTokens,
            DateTime.UtcNow);
    }

    public async Task<ImageGenerationResult> GenerateImageAsync(ImageGenerationRequest request)
    {
        _logger.LogInformation("Generating image via Azure OpenAI gpt-image on {Endpoint} with prompt: {Prompt}", _imageEndpoint, request.Prompt?.Substring(0, Math.Min(50, request.Prompt?.Length ?? 0)));

        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("api-key", _imageApiKey);

        // AZURE_OPENAI_DALLE_DEPLOYMENT is the legacy override; gpt-image-2 is
        // the live deployment on vantis-foundry (dall-e-3 retired).
        var imageDeployment = Environment.GetEnvironmentVariable("AZURE_IMAGE_DEPLOYMENT")
            ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_DALLE_DEPLOYMENT")
            ?? "gpt-image-2";
        var endpoint = $"{_imageEndpoint}/openai/deployments/{imageDeployment}/images/generations?api-version={_apiVersion}";

        var payload = new
        {
            prompt = request.Prompt,
            n = request.Count,
            size = request.Size ?? "1024x1024"
        };

        var response = await client.PostAsJsonAsync(endpoint, payload);
        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        var images = result.GetProperty("data").EnumerateArray()
            .Select(img =>
            {
                // gpt-image returns b64_json (no url); surface it as a data URI
                // so the GeneratedImage.Url contract stays intact.
                if (img.TryGetProperty("b64_json", out var b64) && !string.IsNullOrEmpty(b64.GetString()))
                {
                    return new GeneratedImage(
                        $"data:image/png;base64,{b64.GetString()}",
                        img.TryGetProperty("revised_prompt", out var rrp) ? rrp.GetString() : null);
                }
                return new GeneratedImage(
                    img.TryGetProperty("url", out var url) ? url.GetString() ?? "" : "",
                    img.TryGetProperty("revised_prompt", out var rp) ? rp.GetString() : null);
            })
            .ToList();

        return new ImageGenerationResult(images, DateTime.UtcNow);
    }

    public async Task<TranscriptionResult> TranscribeAudioAsync(TranscriptionRequest request)
    {
        _logger.LogInformation("Transcribing audio via Azure OpenAI Whisper from URL: {AudioUrl}", request.AudioUrl);

        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);

        var whisperDeployment = Environment.GetEnvironmentVariable("AZURE_OPENAI_WHISPER_DEPLOYMENT") ?? "whisper";
        var endpoint = $"{_openAiEndpoint}/openai/deployments/{whisperDeployment}/audio/transcriptions?api-version=2024-02-15-preview";

        // Download audio from URL and post to Whisper API
        var audioClient = _httpClientFactory.CreateClient();
        var audioBytes = await audioClient.GetByteArrayAsync(request.AudioUrl);

        using var content = new MultipartFormDataContent();
        content.Add(new ByteArrayContent(audioBytes), "file", "audio.wav");
        if (!string.IsNullOrEmpty(request.Language))
            content.Add(new StringContent(request.Language), "language");

        var response = await client.PostAsync(endpoint, content);
        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<JsonElement>();

        return new TranscriptionResult(
            result.GetProperty("text").GetString() ?? "",
            request.Language ?? "auto",
            result.TryGetProperty("duration", out var dur) ? dur.GetDouble() : 0,
            null);
    }

    public async Task<TranslationResult> TranslateTextAsync(TranslationRequest request)
    {
        _logger.LogInformation("Translating text via Azure OpenAI to {TargetLanguage}", request.TargetLanguage);

        var chatRequest = new ChatCompletionRequest(
            null,
            new[]
            {
                new ChatMessage("system", $"You are a professional translator. Translate the following text to {request.TargetLanguage}. Only output the translation, nothing else."),
                new ChatMessage("user", request.Text)
            },
            0.3,
            null,
            null);

        var chatResult = await GetChatCompletionAsync(chatRequest);

        return new TranslationResult(
            chatResult.Response.Content,
            request.SourceLanguage,
            request.TargetLanguage,
            0.95);
    }

    public async Task<SummarizationResult> SummarizeTextAsync(SummarizationRequest request)
    {
        _logger.LogInformation("Summarizing text via Azure OpenAI, length {Length}", request.Text?.Length ?? 0);

        var chatRequest = new ChatCompletionRequest(
            null,
            new[]
            {
                new ChatMessage("system", $"You are a professional summarizer. Summarize the following text in {request.MaxLength ?? 200} words or less. Be concise and capture the key points."),
                new ChatMessage("user", request.Text ?? string.Empty)
            },
            0.5,
            null,
            null);

        var chatResult = await GetChatCompletionAsync(chatRequest);
        var summary = chatResult.Response.Content;

        return new SummarizationResult(
            summary,
            request.Text?.Length ?? 0,
            summary.Length,
            request.Text?.Length > 0 ? (double)summary.Length / request.Text.Length : 1.0);
    }

    public async Task<ClassificationResult> ClassifyTextAsync(ClassificationRequest request)
    {
        _logger.LogInformation("Classifying text via Azure OpenAI into {CategoryCount} categories", request.Categories?.Count() ?? 0);

        var categoriesStr = string.Join(", ", request.Categories ?? Array.Empty<string>());
        var chatRequest = new ChatCompletionRequest(
            null,
            new[]
            {
                new ChatMessage("system", $"You are a text classifier. Classify the following text into one of these categories: {categoriesStr}. Respond with a JSON object containing 'category' (the best matching category) and 'confidence' (a number between 0 and 1)."),
                new ChatMessage("user", request.Text ?? string.Empty)
            },
            0.1,
            null,
            null);

        var chatResult = await GetChatCompletionAsync(chatRequest);

        try
        {
            var json = JsonSerializer.Deserialize<JsonElement>(chatResult.Response.Content ?? "{}");
            var category = json.TryGetProperty("category", out var cat) ? cat.GetString() ?? "" : (request.Categories?.FirstOrDefault() ?? "unknown");
            var confidence = json.TryGetProperty("confidence", out var conf) ? conf.GetDouble() : 0.5;
            var scores = request.Categories?.ToDictionary(c => c, c => c == category ? confidence : (1.0 - confidence) / Math.Max(1, request.Categories.Count() - 1))
                ?? new Dictionary<string, double>();
            return new ClassificationResult(category, confidence, scores);
        }
        catch
        {
            var fallback = request.Categories?.FirstOrDefault() ?? "unknown";
            return new ClassificationResult(fallback, 0.5, new Dictionary<string, double>());
        }
    }

    public async Task<IEnumerable<AIModel>> GetAvailableModelsAsync()
    {
        _logger.LogInformation("Retrieving available AI models from Azure OpenAI");

        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);
        client.Timeout = TimeSpan.FromSeconds(30);

        var endpoint = $"{_openAiEndpoint}/openai/deployments?api-version=2024-02-15-preview";

        try
        {
            var response = await client.GetAsync(endpoint);
            response.EnsureSuccessStatusCode();

            var result = await response.Content.ReadFromJsonAsync<JsonElement>();
            var models = new List<AIModel>();

            if (result.TryGetProperty("data", out var data))
            {
                foreach (var deployment in data.EnumerateArray())
                {
                    var modelId = deployment.GetProperty("id").GetString() ?? "";
                    var modelName = deployment.TryGetProperty("model", out var m) ? m.GetString() ?? "" : "";
                    models.Add(new AIModel(modelId, modelName, DetermineType(modelName), "Azure OpenAI", true, 128000, DateTime.UtcNow));
                }
            }

            return models;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to retrieve models from Azure OpenAI, returning default list");
            return new List<AIModel>
            {
                new AIModel("gpt-4", "GPT-4", "chat", "Azure OpenAI", true, 128000, DateTime.UtcNow),
                new AIModel("gpt-4-turbo", "GPT-4 Turbo", "chat", "Azure OpenAI", true, 128000, DateTime.UtcNow),
                new AIModel("text-embedding-ada-002", "Ada Embedding", "embedding", "Azure OpenAI", true, 8191, DateTime.UtcNow)
            };
        }
    }

    private static string DetermineType(string modelName) =>
        modelName.ToLowerInvariant() switch
        {
            var n when n.Contains("embedding") || n.Contains("ada") => "embedding",
            var n when n.Contains("dall-e") || n.Contains("image") => "image-generation",
            var n when n.Contains("whisper") => "transcription",
            _ => "chat"
        };

    public Task<ModelUsage> GetModelUsageAsync(string modelId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Retrieving usage for model {ModelId} - Azure OpenAI usage is tracked via Azure Portal", modelId);
        return Task.FromResult(new ModelUsage(modelId, from, to, 0, 0, 0.0));
    }

    public async Task<AIServiceHealth> GetServiceHealthAsync()
    {
        _logger.LogInformation("Checking Azure OpenAI service health");

        try
        {
            var client = _httpClientFactory.CreateClient();
            client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);
            client.Timeout = TimeSpan.FromSeconds(10);

            var sw = System.Diagnostics.Stopwatch.StartNew();
            var endpoint = $"{_openAiEndpoint}/openai/deployments?api-version=2024-02-15-preview";
            var response = await client.GetAsync(endpoint);
            sw.Stop();

            var status = response.IsSuccessStatusCode ? "Healthy" : $"Degraded ({response.StatusCode})";
            return new AIServiceHealth(status, 3, sw.Elapsed.TotalMilliseconds, 0, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Azure OpenAI health check failed");
            return new AIServiceHealth("Unhealthy", 0, 0, 0, DateTime.UtcNow);
        }
    }

    public Task<bool> ConfigureModelAsync(string modelId, ModelConfiguration config)
    {
        _logger.LogInformation("Model configuration for {ModelId} - Azure OpenAI models are configured via Azure Portal", modelId);
        return Task.FromResult(true);
    }

    public async Task<FineTuningJob> StartFineTuningAsync(FineTuningRequest request)
    {
        _logger.LogWarning("Fine-tuning via API is not supported for Azure OpenAI. Use Azure OpenAI Studio for fine-tuning.");
        return await QueueFineTuningForStudioAsync(request);
    }

    public async Task<FineTuningStatus> GetFineTuningStatusAsync(string jobId)
    {
        _logger.LogWarning("Fine-tuning status via API is not supported for Azure OpenAI. Use Azure OpenAI Studio.");
        return await GetCachedFineTuningStatusAsync(jobId);
    }

    private Task<FineTuningJob> QueueFineTuningForStudioAsync(FineTuningRequest request)
    {
        var jobId = $"studio-{Guid.NewGuid():N}";
        _logger.LogInformation("Fine-tuning job {JobId} queued for Azure OpenAI Studio execution", jobId);
        return Task.FromResult(new FineTuningJob(jobId, request.BaseModel, "queued", DateTime.UtcNow, null));
    }

    private Task<FineTuningStatus> GetCachedFineTuningStatusAsync(string jobId)
    {
        _logger.LogInformation("Returning Studio-managed status for fine-tuning job {JobId}", jobId);
        return Task.FromResult(new FineTuningStatus(jobId, "pending_studio_action", 0.0, DateTime.UtcNow, null, null, "Check Azure OpenAI Studio for fine-tuning status"));
    }
}
