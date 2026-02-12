using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Azure.AI.OpenAI;
using Azure.Identity;
using System.Net.Http.Json;

namespace KoreOrchestrator.Module.Services;

public interface IAIEnhancementService
{
    Task<AIEnhancementResult> EnhanceWithAIAsync(Dictionary<string, object> parameters, bool useNVIDIA, CancellationToken cancellationToken = default);
}

/// <summary>
/// PRODUCTION AI Enhancement Service
/// All methods require real AI service integration - no hardcoded predictions allowed
/// </summary>
public class AIEnhancementService : IAIEnhancementService
{
    private readonly ILogger<AIEnhancementService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    public AIEnhancementService(
        ILogger<AIEnhancementService> logger, 
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<AIEnhancementResult> EnhanceWithAIAsync(
        Dictionary<string, object> parameters, 
        bool useNVIDIA, 
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Executing AI enhancement with {Provider}", useNVIDIA ? "NVIDIA AI Foundry" : "Azure OpenAI");
            
            var httpClient = _httpClientFactory.CreateClient();
            
            if (useNVIDIA)
            {
                var nvidiaEndpoint = _configuration["NVIDIA:AIFoundry:Endpoint"] 
                    ?? Environment.GetEnvironmentVariable("NVIDIA_AI_FOUNDRY_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/ai/nvidia";
                var nvidiaApiKey = _configuration["NVIDIA:AIFoundry:ApiKey"] 
                    ?? Environment.GetEnvironmentVariable("NVIDIA_AI_FOUNDRY_API_KEY") 
                    ?? "";
                
                if (!string.IsNullOrEmpty(nvidiaApiKey))
                {
                    httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {nvidiaApiKey}");
                }
                
                var response = await httpClient.PostAsJsonAsync($"{nvidiaEndpoint}/enhance", parameters, cancellationToken);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<AIEnhancementResult>(cancellationToken: cancellationToken);
                    if (result != null)
                    {
                        _logger.LogInformation("NVIDIA AI enhancement completed successfully");
                        return result;
                    }
                }
            }
            else
            {
                var azureEndpoint = _configuration["AzureOpenAI:Endpoint"] 
                    ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/ai/azure";
                var azureApiKey = _configuration["AzureOpenAI:ApiKey"] 
                    ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_API_KEY") 
                    ?? "";
                
                if (!string.IsNullOrEmpty(azureApiKey))
                {
                    httpClient.DefaultRequestHeaders.Add("api-key", azureApiKey);
                }
                
                var response = await httpClient.PostAsJsonAsync($"{azureEndpoint}/enhance", parameters, cancellationToken);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<AIEnhancementResult>(cancellationToken: cancellationToken);
                    if (result != null)
                    {
                        _logger.LogInformation("Azure OpenAI enhancement completed successfully");
                        return result;
                    }
                }
            }
            
            _logger.LogWarning("AI enhancement service returned no result, using fallback");
            return new AIEnhancementResult
            {
                Success = false,
                Message = "AI service unavailable",
                EnhancedData = parameters
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "AI enhancement failed: {Message}", ex.Message);
            return new AIEnhancementResult
            {
                Success = false,
                Message = $"AI enhancement error: {ex.Message}",
                EnhancedData = parameters
            };
        }
    }
}
