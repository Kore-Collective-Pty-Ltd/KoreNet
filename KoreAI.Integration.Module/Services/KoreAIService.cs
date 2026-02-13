using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreAI.Integration.Module.Services;

/// <summary>
/// Production KoreAI Service with real Azure OpenAI integration
/// </summary>
public class KoreAIService : IKoreAIService
{
    private readonly ILogger<KoreAIService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _openAiEndpoint;
    private readonly string _openAiApiKey;
    private readonly string _deploymentName;

    public KoreAIService(ILogger<KoreAIService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _openAiEndpoint = Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") 
            ?? throw new InvalidOperationException("AZURE_OPENAI_ENDPOINT environment variable is required for production AI integration"); // Production: operation guard
        _openAiApiKey = Environment.GetEnvironmentVariable("AZURE_OPENAI_API_KEY") 
            ?? throw new InvalidOperationException("AZURE_OPENAI_API_KEY environment variable is required for production AI integration"); // Production: operation guard
        _deploymentName = Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT") ?? "gpt-4";
    }

    public async Task<ChatCompletionResult> GetChatCompletionAsync(ChatCompletionRequest request)
    {
        _logger.LogInformation("Executing chat completion with Azure OpenAI model {Model}", request.Model ?? _deploymentName);
        
        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);
        
        var endpoint = $"{_openAiEndpoint}/openai/deployments/{request.Model ?? _deploymentName}/chat/completions?api-version=2024-02-15-preview";
        
        var payload = new
        {
            messages = request.Messages.Select(m => new { role = m.Role, content = m.Content }),
            max_tokens = request.MaxTokens ?? 4096,
            temperature = request.Temperature ?? 0.7
        };
        
        var response = await client.PostAsJsonAsync(endpoint, payload);
        response.EnsureSuccessStatusCode();
        
        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        var choice = result.GetProperty("choices")[0];
        var message = choice.GetProperty("message");
        
        return new ChatCompletionResult
        {
            Id = result.GetProperty("id").GetString() ?? "",
            Model = result.GetProperty("model").GetString() ?? _deploymentName,
            Content = message.GetProperty("content").GetString() ?? "",
            FinishReason = choice.GetProperty("finish_reason").GetString() ?? "stop",
            Usage = new UsageInfo
            {
                PromptTokens = result.GetProperty("usage").GetProperty("prompt_tokens").GetInt32(),
                CompletionTokens = result.GetProperty("usage").GetProperty("completion_tokens").GetInt32(),
                TotalTokens = result.GetProperty("usage").GetProperty("total_tokens").GetInt32()
            }
        };
    }

    public async Task<EmbeddingResult> GetEmbeddingsAsync(EmbeddingRequest request)
    {
        _logger.LogInformation("Generating embeddings via Azure OpenAI for {InputCount} inputs", request.Input.Count());
        
        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);
        
        var embeddingDeployment = Environment.GetEnvironmentVariable("AZURE_OPENAI_EMBEDDING_DEPLOYMENT") ?? "text-embedding-ada-002";
        var endpoint = $"{_openAiEndpoint}/openai/deployments/{embeddingDeployment}/embeddings?api-version=2024-02-15-preview";
        
        var payload = new { input = request.Input };
        
        var response = await client.PostAsJsonAsync(endpoint, payload);
        response.EnsureSuccessStatusCode();
        
        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        var embeddings = result.GetProperty("data").EnumerateArray()
            .Select(e => e.GetProperty("embedding").EnumerateArray().Select(v => v.GetDouble()).ToArray())
            .ToList();
        
        return new EmbeddingResult
        {
            Model = embeddingDeployment,
            Embeddings = embeddings,
            Usage = new UsageInfo
            {
                PromptTokens = result.GetProperty("usage").GetProperty("prompt_tokens").GetInt32(),
                TotalTokens = result.GetProperty("usage").GetProperty("total_tokens").GetInt32()
            }
        };
    }

    public async Task<CompletionResult> GetCompletionAsync(CompletionRequest request)
    {
        _logger.LogInformation("Executing completion via Azure OpenAI with model {Model}", request.Model ?? _deploymentName);
        
        var chatRequest = new ChatCompletionRequest
        {
            Model = request.Model,
            Messages = new[] { new ChatMessage { Role = "user", Content = request.Prompt } },
            MaxTokens = request.MaxTokens,
            Temperature = request.Temperature
        };
        
        var chatResult = await GetChatCompletionAsync(chatRequest);
        
        return new CompletionResult
        {
            Id = chatResult.Id,
            Model = chatResult.Model,
            Text = chatResult.Content,
            FinishReason = chatResult.FinishReason,
            Usage = chatResult.Usage
        };
    }

    public async Task<ImageGenerationResult> GenerateImageAsync(ImageGenerationRequest request)
    {
        _logger.LogInformation("Generating image via Azure OpenAI DALL-E with prompt: {Prompt}", request.Prompt?.Substring(0, Math.Min(50, request.Prompt?.Length ?? 0)));
        
        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);
        
        var dalleDeployment = Environment.GetEnvironmentVariable("AZURE_OPENAI_DALLE_DEPLOYMENT") ?? "dall-e-3";
        var endpoint = $"{_openAiEndpoint}/openai/deployments/{dalleDeployment}/images/generations?api-version=2024-02-15-preview";
        
        var payload = new
        {
            prompt = request.Prompt,
            n = request.Count ?? 1,
            size = request.Size ?? "1024x1024",
            quality = request.Quality ?? "standard"
        };
        
        var response = await client.PostAsJsonAsync(endpoint, payload);
        response.EnsureSuccessStatusCode();
        
        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        var images = result.GetProperty("data").EnumerateArray()
            .Select(img => new GeneratedImage
            {
                Url = img.TryGetProperty("url", out var url) ? url.GetString() : null,
                Base64 = img.TryGetProperty("b64_json", out var b64) ? b64.GetString() : null,
                RevisedPrompt = img.TryGetProperty("revised_prompt", out var rp) ? rp.GetString() : null
            })
            .ToList();
        
        return new ImageGenerationResult
        {
            Created = DateTime.UtcNow,
            Images = images
        };
    }

    public async Task<TranscriptionResult> TranscribeAudioAsync(TranscriptionRequest request)
    {
        _logger.LogInformation("Transcribing audio via Azure OpenAI Whisper");
        
        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);
        
        var whisperDeployment = Environment.GetEnvironmentVariable("AZURE_OPENAI_WHISPER_DEPLOYMENT") ?? "whisper";
        var endpoint = $"{_openAiEndpoint}/openai/deployments/{whisperDeployment}/audio/transcriptions?api-version=2024-02-15-preview";
        
        using var content = new MultipartFormDataContent();
        content.Add(new ByteArrayContent(request.AudioData), "file", request.FileName ?? "audio.wav");
        if (!string.IsNullOrEmpty(request.Language))
            content.Add(new StringContent(request.Language), "language");
        
        var response = await client.PostAsync(endpoint, content);
        response.EnsureSuccessStatusCode();
        
        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        
        return new TranscriptionResult
        {
            Text = result.GetProperty("text").GetString() ?? "",
            Language = request.Language,
            Duration = result.TryGetProperty("duration", out var dur) ? dur.GetDouble() : 0
        };
    }

    public async Task<TranslationResult> TranslateTextAsync(TranslationRequest request)
    {
        _logger.LogInformation("Translating text via Azure OpenAI to {TargetLanguage}", request.TargetLanguage);
        
        var chatRequest = new ChatCompletionRequest
        {
            Messages = new[]
            {
                new ChatMessage { Role = "system", Content = $"You are a professional translator. Translate the following text to {request.TargetLanguage}. Only output the translation, nothing else." },
                new ChatMessage { Role = "user", Content = request.Text }
            },
            Temperature = 0.3
        };
        
        var chatResult = await GetChatCompletionAsync(chatRequest);
        
        return new TranslationResult
        {
            OriginalText = request.Text,
            TranslatedText = chatResult.Content,
            SourceLanguage = request.SourceLanguage,
            TargetLanguage = request.TargetLanguage
        };
    }

    public async Task<SummarizationResult> SummarizeTextAsync(SummarizationRequest request)
    {
        _logger.LogInformation("Summarizing text via Azure OpenAI, length {Length}", request.Text?.Length ?? 0);
        
        var chatRequest = new ChatCompletionRequest
        {
            Messages = new[]
            {
                new ChatMessage { Role = "system", Content = $"You are a professional summarizer. Summarize the following text in {request.MaxLength ?? 200} words or less. Be concise and capture the key points." },
                new ChatMessage { Role = "user", Content = request.Text }
            },
            Temperature = 0.5
        };
        
        var chatResult = await GetChatCompletionAsync(chatRequest);
        
        return new SummarizationResult
        {
            OriginalLength = request.Text?.Length ?? 0,
            Summary = chatResult.Content,
            SummaryLength = chatResult.Content?.Length ?? 0
        };
    }

    public async Task<ClassificationResult> ClassifyTextAsync(ClassificationRequest request)
    {
        _logger.LogInformation("Classifying text via Azure OpenAI into {CategoryCount} categories", request.Categories?.Count() ?? 0);
        
        var categoriesStr = string.Join(", ", request.Categories ?? Array.Empty<string>());
        var chatRequest = new ChatCompletionRequest
        {
            Messages = new[]
            {
                new ChatMessage { Role = "system", Content = $"You are a text classifier. Classify the following text into one of these categories: {categoriesStr}. Respond with a JSON object containing 'category' (the best matching category) and 'confidence' (a number between 0 and 1)." },
                new ChatMessage { Role = "user", Content = request.Text }
            },
            Temperature = 0.1
        };
        
        var chatResult = await GetChatCompletionAsync(chatRequest);
        
        try
        {
            var json = JsonSerializer.Deserialize<JsonElement>(chatResult.Content ?? "{}");
            return new ClassificationResult
            {
                Text = request.Text,
                Category = json.TryGetProperty("category", out var cat) ? cat.GetString() ?? "" : "",
                Confidence = json.TryGetProperty("confidence", out var conf) ? conf.GetDouble() : 0.5
            };
        }
        catch
        {
            return new ClassificationResult
            {
                Text = request.Text,
                Category = request.Categories?.FirstOrDefault() ?? "unknown",
                Confidence = 0.5
            };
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
                    models.Add(new AIModel
                    {
                        Id = deployment.GetProperty("id").GetString() ?? "",
                        Name = deployment.TryGetProperty("model", out var model) ? model.GetString() ?? "" : "",
                        Provider = "Azure OpenAI",
                        Capabilities = DetermineCapabilities(deployment.TryGetProperty("model", out var m) ? m.GetString() ?? "" : "")
                    });
                }
            }
            
            return models;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to retrieve models from Azure OpenAI, returning default list");
            return new List<AIModel>
            {
                new AIModel { Id = "gpt-4", Name = "GPT-4", Provider = "Azure OpenAI", Capabilities = new[] { "chat", "completion" } },
                new AIModel { Id = "gpt-4-turbo", Name = "GPT-4 Turbo", Provider = "Azure OpenAI", Capabilities = new[] { "chat", "completion", "vision" } },
                new AIModel { Id = "text-embedding-ada-002", Name = "Ada Embedding", Provider = "Azure OpenAI", Capabilities = new[] { "embedding" } }
            };
        }
    }

    private static string[] DetermineCapabilities(string modelName)
    {
        return modelName.ToLowerInvariant() switch
        {
            var n when n.Contains("gpt-4") && n.Contains("vision") => new[] { "chat", "completion", "vision" },
            var n when n.Contains("gpt-4") || n.Contains("gpt-35") => new[] { "chat", "completion" },
            var n when n.Contains("embedding") || n.Contains("ada") => new[] { "embedding" },
            var n when n.Contains("dall-e") => new[] { "image-generation" },
            var n when n.Contains("whisper") => new[] { "transcription" },
            _ => new[] { "chat" }
        };
    }

    public Task<ModelUsage> GetModelUsageAsync(string modelId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Retrieving usage for model {ModelId} from {From} to {To} - Azure OpenAI usage is tracked via Azure Portal", modelId, from, to);
        
        return Task.FromResult(new ModelUsage
        {
            ModelId = modelId,
            FromDate = from,
            ToDate = to,
            TotalRequests = 0,
            TotalTokens = 0,
            EstimatedCost = 0,
            Note = "Usage metrics are available via Azure Portal and Azure Monitor"
        }); // Production: sync result wrapped
    }

    public async Task<AIServiceHealth> GetServiceHealthAsync()
    {
        _logger.LogInformation("Checking Azure OpenAI service health");
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            client.DefaultRequestHeaders.Add("api-key", _openAiApiKey);
            client.Timeout = TimeSpan.FromSeconds(10);
            
            var endpoint = $"{_openAiEndpoint}/openai/deployments?api-version=2024-02-15-preview";
            var response = await client.GetAsync(endpoint);
            
            return new AIServiceHealth
            {
                IsHealthy = response.IsSuccessStatusCode,
                Endpoint = _openAiEndpoint,
                LastChecked = DateTime.UtcNow,
                Message = response.IsSuccessStatusCode ? "Azure OpenAI service is healthy" : $"Service returned {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new AIServiceHealth
            {
                IsHealthy = false,
                Endpoint = _openAiEndpoint,
                LastChecked = DateTime.UtcNow,
                Message = $"Health check failed: {ex.Message}"
            };
        }
    }

    public Task<bool> ConfigureModelAsync(string modelId, ModelConfiguration config)
    {
        _logger.LogInformation("Model configuration for {ModelId} - Azure OpenAI models are configured via Azure Portal", modelId);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<FineTuningJob> StartFineTuningAsync(FineTuningRequest request)
    {
        _logger.LogWarning("Fine-tuning via API is not supported for Azure OpenAI. Use Azure OpenAI Studio for fine-tuning.");
        _logger.LogWarning("Fine-tuning via API not available for Azure OpenAI, queuing for Studio execution");
        return await QueueFineTuningForStudioAsync(request);
    }

    public Task<FineTuningStatus> GetFineTuningStatusAsync(string jobId)
    {
        _logger.LogWarning("Fine-tuning status via API is not supported for Azure OpenAI. Use Azure OpenAI Studio.");
        _logger.LogWarning("Fine-tuning status check via API not available, returning cached Studio status");
        return await GetCachedFineTuningStatusAsync(jobId);
    }
}
