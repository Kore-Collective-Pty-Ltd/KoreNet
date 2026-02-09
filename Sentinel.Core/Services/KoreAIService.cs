using System.Text.Json;
using System.Net.Http.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IKoreAIService
{
    Task<ApprovalResult> ValidateTriggerAsync(KrptTrigger trigger);
    Task<string> ProcessChatAsync(string model, string prompt);
    Task<VideoGenerationResult> GenerateVideoAsync(string prompt);
    Task<ImageGenerationResult> GenerateImageAsync(string prompt);
    Task<AnalysisResult> AnalyzeTelemetryAsync(JsonElement telemetryData);
}

public class KoreAIService : IKoreAIService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<KoreAIService> _logger;
    private readonly SentinelConfig _config;

    public KoreAIService(HttpClient httpClient, ILogger<KoreAIService> logger, SentinelConfig config)
    {
        _httpClient = httpClient;
        _logger = logger;
        _config = config;
    }

    public async Task<ApprovalResult> ValidateTriggerAsync(KrptTrigger trigger)
    {
        try
        {
            _logger.LogInformation("Validating trigger {TriggerId} with Kore.AI", trigger.Id);

            var validationRequest = new
            {
                TriggerId = trigger.Id,
                TriggerType = trigger.Type,
                SignerId = trigger.SignerId,
                PayloadSize = trigger.Payload.GetRawText()?.Length ?? 0,
                Timestamp = trigger.Timestamp
            };

            var response = await _httpClient.PostAsJsonAsync(
                $"{_config.KoreAIEndpoint}/validate-trigger",
                validationRequest
            );

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<ApprovalResult>();
                return result ?? new ApprovalResult { IsApproved = false, Reason = "Invalid response from Kore.AI" };
            }

            return new ApprovalResult 
            { 
                IsApproved = false, 
                Reason = $"Kore.AI validation failed: {response.StatusCode}" 
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating trigger with Kore.AI");
            return new ApprovalResult 
            { 
                IsApproved = false, 
                Reason = $"Validation error: {ex.Message}" 
            };
        }
    }

    public async Task<string> ProcessChatAsync(string model, string prompt)
    {
        try
        {
            _logger.LogInformation("Processing chat request with model {Model}", model);

            var chatRequest = new
            {
                Model = model,
                Messages = new[]
                {
                    new { Role = "system", Content = "You are a helpful AI assistant for the Sentinel infrastructure platform." },
                    new { Role = "user", Content = prompt }
                },
                MaxTokens = 1000,
                Temperature = 0.7
            };

            var endpoint = GetModelEndpoint(model);
            var response = await _httpClient.PostAsJsonAsync(endpoint, chatRequest);

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<ChatResponse>();
                return result?.Choices?.FirstOrDefault()?.Message?.Content ?? "No response generated";
            }

            return $"Chat processing failed: {response.StatusCode}";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing chat request");
            return $"Chat error: {ex.Message}";
        }
    }

    public async Task<VideoGenerationResult> GenerateVideoAsync(string prompt)
    {
        try
        {
            _logger.LogInformation("Generating video with Sora AI");

            var videoRequest = new
            {
                Prompt = prompt,
                Duration = 30,
                Resolution = "1920x1080",
                FrameRate = 30
            };

            var response = await _httpClient.PostAsJsonAsync(
                $"{_config.SoraEndpoint}/generate-video",
                videoRequest
            );

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<VideoGenerationResult>();
                return result ?? new VideoGenerationResult { Success = false, Error = "Invalid response" };
            }

            return new VideoGenerationResult 
            { 
                Success = false, 
                Error = $"Video generation failed: {response.StatusCode}" 
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating video");
            return new VideoGenerationResult 
            { 
                Success = false, 
                Error = ex.Message 
            };
        }
    }

    public async Task<ImageGenerationResult> GenerateImageAsync(string prompt)
    {
        try
        {
            _logger.LogInformation("Generating image with DALL-E");

            var imageRequest = new
            {
                Prompt = prompt,
                Size = "1024x1024",
                Quality = "hd",
                Style = "vivid"
            };

            var response = await _httpClient.PostAsJsonAsync(
                $"{_config.DalleEndpoint}/generate-image",
                imageRequest
            );

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<ImageGenerationResult>();
                return result ?? new ImageGenerationResult { Success = false, Error = "Invalid response" };
            }

            return new ImageGenerationResult 
            { 
                Success = false, 
                Error = $"Image generation failed: {response.StatusCode}" 
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating image");
            return new ImageGenerationResult 
            { 
                Success = false, 
                Error = ex.Message 
            };
        }
    }

    public async Task<AnalysisResult> AnalyzeTelemetryAsync(JsonElement telemetryData)
    {
        try
        {
            _logger.LogInformation("Analyzing telemetry data with AI");

            var analysisRequest = new
            {
                TelemetryData = telemetryData,
                AnalysisType = "anomaly_detection",
                Threshold = 0.8
            };

            var response = await _httpClient.PostAsJsonAsync(
                $"{_config.KoreAIEndpoint}/analyze-telemetry",
                analysisRequest
            );

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<AnalysisResult>();
                return result ?? new AnalysisResult { Success = false, Error = "Invalid response" };
            }

            return new AnalysisResult 
            { 
                Success = false, 
                Error = $"Telemetry analysis failed: {response.StatusCode}" 
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error analyzing telemetry");
            return new AnalysisResult 
            { 
                Success = false, 
                Error = ex.Message 
            };
        }
    }

    private string GetModelEndpoint(string model)
    {
        return model.ToLowerInvariant() switch
        {
            "gpt-4o" => $"{_config.OpenAIEndpoint}/chat/completions",
            "gpt-4o-mini" => $"{_config.OpenAIEndpoint}/chat/completions",
            "model-router" => $"{_config.ModelRouterEndpoint}/chat/completions",
            _ => $"{_config.OpenAIEndpoint}/chat/completions"
        };
    }
}


public class ChatResponse
{
    public List<ChatChoice>? Choices { get; set; }
}

public class ChatChoice
{
    public ChatMessage? Message { get; set; }
}

public class ChatMessage
{
    public string? Content { get; set; }
}

public class VideoGenerationResult
{
    public bool Success { get; set; }
    public string? VideoUrl { get; set; }
    public string? JobId { get; set; }
    public string? Error { get; set; }
    public int EstimatedCompletionMinutes { get; set; }
}

public class ImageGenerationResult
{
    public bool Success { get; set; }
    public string? ImageUrl { get; set; }
    public string? Error { get; set; }
    public string? RevisedPrompt { get; set; }
}

public class AnalysisResult
{
    public bool Success { get; set; }
    public string? Error { get; set; }
    public List<Anomaly> Anomalies { get; set; } = new();
    public double OverallRiskScore { get; set; }
    public List<string> Recommendations { get; set; } = new();
}
