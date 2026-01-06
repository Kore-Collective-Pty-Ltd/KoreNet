using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using global::Common.Fabric.Audit;
using KoreNet.API.Orchestration.Interfaces;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface INvidiaFoundryAdapter
    {
        Task<OrchestrationResult> ProcessAsync(NvidiaRequest request);
    }
    
    public class NvidiaFoundryAdapter : INvidiaFoundryAdapter
    {
        private readonly ILogger<NvidiaFoundryAdapter> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        
        public NvidiaFoundryAdapter(
            ILogger<NvidiaFoundryAdapter> logger, 
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _auditTrail = auditTrail;
        }
        
        public async Task<OrchestrationResult> ProcessAsync(NvidiaRequest request)
        {
            _logger.LogInformation("Processing Nvidia AI Foundry request");
            
            try
            {
                var nvidiaBaseUrl = _configuration["Nvidia:BaseUrl"] ?? "https://api.nvcf.nvidia.com";
                var apiKey = _configuration["Nvidia:ApiKey"] ?? Environment.GetEnvironmentVariable("NVIDIA_API_KEY");
                
                if (string.IsNullOrEmpty(apiKey))
                {
                    _logger.LogWarning("Nvidia API key not configured");
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = "Nvidia API key not configured" 
                    };
                }
                
                var client = _httpClientFactory.CreateClient("Nvidia");
                client.BaseAddress = new Uri(nvidiaBaseUrl);
                client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", apiKey);
                client.Timeout = TimeSpan.FromSeconds(120);
                
                var payload = new
                {
                    model = request.ModelName,
                    input = request.Input,
                    parameters = request.Parameters
                };
                
                var content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json"
                );
                
                var response = await client.PostAsync("/api/nvcf/inference", content);
                response.EnsureSuccessStatusCode();
                
                var responseBody = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseBody);
                
                await _auditTrail.LogAsync("OrchestrationNvidiaProcessed", new
                {
                    success = true,
                    model = request.ModelName
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Nvidia AI Foundry processed successfully",
                    Result = result
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "Nvidia API request failed");
                return new OrchestrationResult 
                { 
                    Success = false, 
                    Message = $"Nvidia API error: {ex.Message}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process Nvidia request");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
    }
    
    public class NvidiaRequest
    {
        public string ModelName { get; set; }
        public object Input { get; set; }
        public Dictionary<string, object> Parameters { get; set; }
    }
    
    public class NvidiaResponse
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public object Result { get; set; }
    }
}
