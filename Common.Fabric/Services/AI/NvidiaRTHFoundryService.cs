using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading.Tasks;

namespace Common.Fabric.Services.AI
{
    public interface INvidiaRTHFoundryService
    {
        Task<string> InferenceAsync(string modelName, string prompt, Dictionary<string, object>? parameters = null);
        Task<List<float>> GenerateEmbeddingsAsync(string text, string modelName = "nv-embedqa-e5-v5");
        Task<object> AcceleratedInferenceAsync(string personaName, string operation, object payload);
    }

    public class NvidiaRTHFoundryService : INvidiaRTHFoundryService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<NvidiaRTHFoundryService> _logger;
        private readonly string _projectName;
        private readonly bool _isConfigured;

        public NvidiaRTHFoundryService(
            HttpClient httpClient,
            IConfiguration configuration,
            ILogger<NvidiaRTHFoundryService> logger)
        {
            _httpClient = httpClient;
            _logger = logger;
            _projectName = configuration["Azure:NvidiaRTH:ProjectName"] ?? "rth-foundry-project";

            var nvidiaEndpoint = configuration["Azure:NvidiaRTH:Endpoint"] ?? "https://ai.azure.com";
            var nvidiaApiKey = configuration["Azure:NvidiaRTH:ApiKey"] ?? Environment.GetEnvironmentVariable("NVIDIA_RTH_API_KEY");

            _isConfigured = !string.IsNullOrEmpty(nvidiaApiKey);

            if (_isConfigured)
            {
                _httpClient.BaseAddress = new Uri(nvidiaEndpoint);
                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {nvidiaApiKey}");
                _logger.LogInformation("NVIDIA RTH Foundry service configured for project: {ProjectName}", _projectName);
            }
            else
            {
                _logger.LogWarning("NVIDIA RTH API key not configured, inference will use fallback");
            }
        }

        public async Task<string> InferenceAsync(string modelName, string prompt, Dictionary<string, object>? parameters = null)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("NVIDIA RTH not configured, returning mock inference result");
                return $"[Mock Inference] Response to: {prompt}";
            }

            try
            {
                var payload = new
                {
                    model = modelName,
                    messages = new[]
                    {
                        new { role = "user", content = prompt }
                    },
                    temperature = parameters?.ContainsKey("temperature") == true ? parameters["temperature"] : 0.7,
                    max_tokens = parameters?.ContainsKey("max_tokens") == true ? parameters["max_tokens"] : 1000,
                    top_p = parameters?.ContainsKey("top_p") == true ? parameters["top_p"] : 0.9
                };

                var response = await _httpClient.PostAsJsonAsync($"/projects/{_projectName}/chat/completions", payload);
                response.EnsureSuccessStatusCode();

                var result = await response.Content.ReadFromJsonAsync<JsonDocument>();
                var inferenceResult = result?.RootElement
                    .GetProperty("choices")[0]
                    .GetProperty("message")
                    .GetProperty("content")
                    .GetString() ?? "";

                _logger.LogInformation("NVIDIA RTH inference completed for model {ModelName}", modelName);
                return inferenceResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during NVIDIA RTH inference for model {ModelName}", modelName);
                return $"[Error] Inference failed: {ex.Message}";
            }
        }

        public async Task<List<float>> GenerateEmbeddingsAsync(string text, string modelName = "nv-embedqa-e5-v5")
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("NVIDIA RTH not configured, returning empty embeddings");
                return new List<float>();
            }

            try
            {
                var payload = new
                {
                    model = modelName,
                    input = text
                };

                var response = await _httpClient.PostAsJsonAsync($"/projects/{_projectName}/embeddings", payload);
                response.EnsureSuccessStatusCode();

                var result = await response.Content.ReadFromJsonAsync<JsonDocument>();
                var embeddingArray = result?.RootElement
                    .GetProperty("data")[0]
                    .GetProperty("embedding");

                var embeddings = new List<float>();
                if (embeddingArray.HasValue)
                {
                    foreach (var item in embeddingArray.Value.EnumerateArray())
                    {
                        embeddings.Add((float)item.GetDouble());
                    }
                }

                _logger.LogInformation("Generated embeddings for text using NVIDIA RTH model {ModelName}", modelName);
                return embeddings;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating embeddings with NVIDIA RTH for model {ModelName}", modelName);
                return new List<float>();
            }
        }

        public async Task<object> AcceleratedInferenceAsync(string personaName, string operation, object payload)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("NVIDIA RTH not configured, returning mock accelerated result");
                return new
                {
                    Status = "mock",
                    Message = $"Mock accelerated inference for {personaName}",
                    Operation = operation,
                    Timestamp = DateTime.UtcNow
                };
            }

            try
            {
                var requestPayload = new
                {
                    PersonaName = personaName,
                    Operation = operation,
                    Payload = payload,
                    AccelerationType = "A100-GPU",
                    Priority = "high"
                };

                var response = await _httpClient.PostAsJsonAsync($"/projects/{_projectName}/accelerated-inference", requestPayload);
                response.EnsureSuccessStatusCode();

                var result = await response.Content.ReadFromJsonAsync<object>();
                _logger.LogInformation("NVIDIA RTH accelerated inference completed for persona {PersonaName}, operation {Operation}", 
                    personaName, operation);

                return result ?? new object();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during NVIDIA RTH accelerated inference for persona {PersonaName}", personaName);
                return new
                {
                    Status = "error",
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                };
            }
        }
    }
}
