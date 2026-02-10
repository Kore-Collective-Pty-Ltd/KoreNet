using KoreNet.API.Utilities;
using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;
using KoreNet.API.Orchestration.Interfaces;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface IMLDataIntegrationAdapter
    {
        Task<OrchestrationResult> TrainModelAsync(MLTrainRequest request);
        Task<OrchestrationResult> PredictAsync(MLPredictRequest request);
        Task<OrchestrationResult> IntegrateSystemDataAsync(SystemDataRequest request);
    }
    
    public class MLDataIntegrationAdapter : IMLDataIntegrationAdapter
    {
        private readonly ILogger<MLDataIntegrationAdapter> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        
        public MLDataIntegrationAdapter(
            ILogger<MLDataIntegrationAdapter> logger,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _auditTrail = auditTrail;
        }
        
        public async Task<OrchestrationResult> TrainModelAsync(MLTrainRequest request)
        {
            _logger.LogInformation("Training ML model");
            
            try
            {
                var mlServiceUrl = _configuration["ML:ServiceUrl"] ?? "https://ml.korenet.cloud";
                var apiKey = _configuration["ML:ApiKey"] ?? Environment.GetEnvironmentVariable("ML_API_KEY");
                
                if (string.IsNullOrEmpty(apiKey))
                {
                    _logger.LogWarning("ML API key not configured");
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = "ML API key not configured" 
                    };
                }
                
                var client = _httpClientFactory.CreateClient("ML");
                client.BaseAddress = new Uri(mlServiceUrl);
                client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
                client.Timeout = TimeSpan.FromMinutes(30); // ML training can take time
                
                var payload = new
                {
                    modelName = request.ModelName,
                    dataSource = request.DataSource,
                    parameters = request.Parameters
                };
                
                var content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json"
                );
                
                var response = await client.PostAsync("/api/ml/train", content);
                response.EnsureSuccessStatusCode();
                
                var responseBody = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseBody);
                
                var modelId = result.GetProperty("modelId").GetString();
                
                await _auditTrail.LogAsync("OrchestrationMLModelTrained", new
                {
                    success = true,
                    modelId,
                    modelName = LogSanitizer.SanitizeForLog(request.ModelName)
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "ML model trained successfully",
                    Result = new { ModelId = modelId }
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "ML training API request failed");
                return new OrchestrationResult 
                { 
                    Success = false, 
                    Message = $"ML API error: {ex.Message}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to train ML model");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
        
        public async Task<OrchestrationResult> PredictAsync(MLPredictRequest request)
        {
            _logger.LogInformation("Running ML prediction");
            
            try
            {
                var mlServiceUrl = _configuration["ML:ServiceUrl"] ?? "https://ml.korenet.cloud";
                var apiKey = _configuration["ML:ApiKey"] ?? Environment.GetEnvironmentVariable("ML_API_KEY");
                
                if (string.IsNullOrEmpty(apiKey))
                {
                    _logger.LogWarning("ML API key not configured");
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = "ML API key not configured" 
                    };
                }
                
                var client = _httpClientFactory.CreateClient("ML");
                client.BaseAddress = new Uri(mlServiceUrl);
                client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
                client.Timeout = TimeSpan.FromSeconds(60);
                
                var payload = new
                {
                    modelId = request.ModelId,
                    input = request.Input
                };
                
                var content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json"
                );
                
                var response = await client.PostAsync("/api/ml/predict", content);
                response.EnsureSuccessStatusCode();
                
                var responseBody = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseBody);
                
                await _auditTrail.LogAsync("OrchestrationMLPrediction", new
                {
                    success = true,
                    modelId = LogSanitizer.Hash(request.ModelId)
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "ML prediction completed successfully",
                    Result = result
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "ML prediction API request failed");
                return new OrchestrationResult 
                { 
                    Success = false, 
                    Message = $"ML API error: {ex.Message}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to run ML prediction");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
        
        public async Task<OrchestrationResult> IntegrateSystemDataAsync(SystemDataRequest request)
        {
            _logger.LogInformation("Integrating ML across all system data");
            
            try
            {
                var mlServiceUrl = _configuration["ML:ServiceUrl"] ?? "https://ml.korenet.cloud";
                var apiKey = _configuration["ML:ApiKey"] ?? Environment.GetEnvironmentVariable("ML_API_KEY");
                
                if (string.IsNullOrEmpty(apiKey))
                {
                    _logger.LogWarning("ML API key not configured");
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = "ML API key not configured" 
                    };
                }
                
                var client = _httpClientFactory.CreateClient("ML");
                client.BaseAddress = new Uri(mlServiceUrl);
                client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
                client.Timeout = TimeSpan.FromMinutes(60); // System-wide integration can take time
                
                var payload = new
                {
                    dataSources = request.DataSources,
                    purpose = request.Purpose
                };
                
                var content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json"
                );
                
                var response = await client.PostAsync("/api/ml/integrate", content);
                response.EnsureSuccessStatusCode();
                
                var responseBody = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseBody);
                
                await _auditTrail.LogAsync("OrchestrationMLSystemIntegration", new
                {
                    success = true,
                    dataSourceCount = request.DataSources?.Length ?? 0,
                    purpose = LogSanitizer.SanitizeForLog(request.Purpose)
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "System data integrated for ML successfully",
                    Result = result
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "ML integration API request failed");
                return new OrchestrationResult 
                { 
                    Success = false, 
                    Message = $"ML API error: {ex.Message}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to integrate system data for ML");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
    }
    
    public class MLTrainRequest
    {
        public string ModelName { get; set; }
        public string DataSource { get; set; }
        public Dictionary<string, object> Parameters { get; set; }
    }
    
    public class MLPredictRequest
    {
        public string ModelId { get; set; }
        public object Input { get; set; }
    }
    
    public class SystemDataRequest
    {
        public string[] DataSources { get; set; }
        public string Purpose { get; set; }
    }
    
    public class MLResponse
    {
        public bool Success { get; set; }
        public string ModelId { get; set; }
        public object Prediction { get; set; }
        public string Message { get; set; }
    }
}
