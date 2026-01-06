using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using global::Common.Fabric.Audit;
using KoreNet.API.Orchestration.Interfaces;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface IBenjiiAdapter
    {
        Task<OrchestrationResult> ProcessAsync(BenjiiRequest request);
    }
    
    public class BenjiiAdapter : IBenjiiAdapter
    {
        private readonly ILogger<BenjiiAdapter> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        
        public BenjiiAdapter(
            ILogger<BenjiiAdapter> logger, 
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _auditTrail = auditTrail;
        }
        
        public async Task<OrchestrationResult> ProcessAsync(BenjiiRequest request)
        {
            _logger.LogInformation("Processing Benjii AI request");
            
            try
            {
                var benjiiBaseUrl = _configuration["Benjii:BaseUrl"] ?? "https://benjii.korenet.cloud";
                var apiKey = _configuration["Benjii:ApiKey"] ?? Environment.GetEnvironmentVariable("BENJII_API_KEY");
                
                if (string.IsNullOrEmpty(apiKey))
                {
                    _logger.LogWarning("Benjii API key not configured");
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = "Benjii API key not configured" 
                    };
                }
                
                var client = _httpClientFactory.CreateClient("Benjii");
                client.BaseAddress = new Uri(benjiiBaseUrl);
                client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
                client.Timeout = TimeSpan.FromSeconds(60);
                
                var payload = new
                {
                    query = request.Query,
                    context = request.Context
                };
                
                var content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json"
                );
                
                var response = await client.PostAsync("/api/ai/process", content);
                response.EnsureSuccessStatusCode();
                
                var responseBody = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseBody);
                
                await _auditTrail.LogAsync("OrchestrationBenjiiProcessed", new
                {
                    success = true,
                    queryLength = request.Query?.Length ?? 0
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Benjii AI processed successfully",
                    Result = result
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "Benjii API request failed");
                return new OrchestrationResult 
                { 
                    Success = false, 
                    Message = $"Benjii API error: {ex.Message}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process Benjii request");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
    }
    
    public class BenjiiRequest
    {
        public string Query { get; set; }
        public Dictionary<string, object> Context { get; set; }
    }
    
    public class BenjiiResponse
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public object Result { get; set; }
    }
}
