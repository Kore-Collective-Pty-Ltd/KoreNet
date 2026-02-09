using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public class NvidiaAIFoundryService : INvidiaAIFoundryService
    {
        private readonly ILogger<NvidiaAIFoundryService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreOmniOrchestrationClient? _orchestrationClient;
        private readonly HttpClient _httpClient;
        private readonly string _nvidiaApiKey;
        private readonly string _nvidiaApiEndpoint;

        public NvidiaAIFoundryService(
            ILogger<NvidiaAIFoundryService> logger,
            IAuditTrail auditTrail,
            IHttpClientFactory httpClientFactory,
            IKoreOmniOrchestrationClient? orchestrationClient = null)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _orchestrationClient = orchestrationClient;
            _httpClient = httpClientFactory.CreateClient("NvidiaAI");
            
            // PRODUCTION: Require NVIDIA AI Foundry API credentials
            _nvidiaApiKey = Environment.GetEnvironmentVariable("NVIDIA_AI_FOUNDRY_API_KEY")
                ?? throw new InvalidOperationException("NVIDIA_AI_FOUNDRY_API_KEY environment variable is required for production AI inference"); // Production: operation guard
            _nvidiaApiEndpoint = Environment.GetEnvironmentVariable("NVIDIA_AI_FOUNDRY_ENDPOINT")
                ?? "https://api.nvcf.nvidia.com/v2/nvcf/pexec/functions";
        }

        public async Task<NvidiaAIResponse> ProcessWithNvidiaAIAsync(NvidiaAIRequest request, CancellationToken ct = default)
        {
            var startTime = DateTime.UtcNow;
            _logger.LogInformation("Processing NVIDIA AI request for model: {Model}, Task: {Task}", 
                request.ModelName, request.TaskType);

            await _auditTrail.LogAsync($"NvidiaAIFoundry_ProcessRequest", new
            {
                modelName = request.ModelName,
                taskType = request.TaskType,
                inputCount = request.Inputs.Count,
                timestamp = startTime
            });

            if (_orchestrationClient != null)
            {
                await _orchestrationClient.PublishEventAsync(new KoreOmniEvent
                {
                    OperationType = "NvidiaAI.ProcessRequest",
                    ServiceName = "NvidiaAIFoundryService",
                    ModuleName = "Common.Fabric",
                    KoreId = "SYSTEM",
                    PersonaLevel = "OMNIVERSAL",
                    Status = "PROCESSING",
                    Context = new Dictionary<string, object>
                    {
                        ["modelName"] = request.ModelName,
                        ["taskType"] = request.TaskType,
                        ["inputCount"] = request.Inputs.Count
                    }
                }, ct);
            }

            // PRODUCTION: Call real NVIDIA AI Foundry API
            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_nvidiaApiEndpoint}/{request.ModelName}");
            httpRequest.Headers.Add("Authorization", $"Bearer {_nvidiaApiKey}");
            httpRequest.Headers.Add("Accept", "application/json");
            
            var payload = new
            {
                inputs = request.Inputs,
                parameters = new
                {
                    task_type = request.TaskType,
                    max_tokens = 1024
                }
            };
            
            httpRequest.Content = new StringContent(
                JsonSerializer.Serialize(payload), 
                Encoding.UTF8, 
                "application/json");
            
            var httpResponse = await _httpClient.SendAsync(httpRequest, ct);
            
            if (!httpResponse.IsSuccessStatusCode)
            {
                var errorContent = await httpResponse.Content.ReadAsStringAsync(ct);
                _logger.LogError("NVIDIA AI Foundry API error: {StatusCode} - {Error}", httpResponse.StatusCode, errorContent);
                
                await _auditTrail.LogAsync("NvidiaAIFoundry_Error", new
                {
                    modelName = request.ModelName,
                    statusCode = httpResponse.StatusCode,
                    error = errorContent
                });
                
                throw new InvalidOperationException($"NVIDIA AI Foundry API error: {httpResponse.StatusCode} - {errorContent}");
            }
            
            var responseContent = await httpResponse.Content.ReadAsStringAsync(ct);
            var apiResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
            
            var response = new NvidiaAIResponse
            {
                Success = true,
                Outputs = new Dictionary<string, object>
                {
                    ["status"] = "processed",
                    ["result"] = responseContent
                },
                ModelVersion = apiResponse.TryGetProperty("model_version", out var version) ? version.GetString() ?? "1.0.0" : "1.0.0",
                InferenceTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds,
                Metadata = new Dictionary<string, object>
                {
                    ["source"] = "NVIDIA_AI_FOUNDRY_PRODUCTION",
                    ["endpoint"] = _nvidiaApiEndpoint
                }
            };

            _logger.LogInformation("NVIDIA AI request processed in {Duration}ms via production API", response.InferenceTimeMs);
            return response;
        }

        public async Task<NvidiaAIResponse> RunInferenceAsync(string modelName, Dictionary<string, object> inputs, CancellationToken ct = default)
        {
            var request = new NvidiaAIRequest
            {
                ModelName = modelName,
                TaskType = "INFERENCE",
                Inputs = inputs
            };

            return await ProcessWithNvidiaAIAsync(request, ct);
        }

        public async Task IntegrateModuleAsync(string moduleName)
        {
            _logger.LogInformation("Integrating module {ModuleName} with NVIDIA AI Foundry", moduleName);
            await _auditTrail.LogAsync("NvidiaAIFoundry_IntegrateModule", new
            {
                moduleName,
                timestamp = DateTime.UtcNow
            });
        }
    }
}
