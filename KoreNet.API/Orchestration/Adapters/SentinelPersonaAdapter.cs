using KoreNet.API.Utilities;
using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using KoreNet.API.Orchestration.Interfaces;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface ISentinelPersonaAdapter
    {
        Task<OrchestrationResult> ProcessAsync(SentinelRequest request);
    }
    
    public class SentinelPersonaAdapter : ISentinelPersonaAdapter
    {
        private readonly ILogger<SentinelPersonaAdapter> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        
        public SentinelPersonaAdapter(
            ILogger<SentinelPersonaAdapter> logger,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _auditTrail = auditTrail;
        }
        
        public async Task<OrchestrationResult> ProcessAsync(SentinelRequest request)
        {
            _logger.LogInformation("Processing Sentinel persona: {Persona}", LogSanitizer.SanitizeForLog(request.Persona));
            
            try
            {
                var sentinelBaseUrl = _configuration["Sentinel:BaseUrl"] ?? "https://sentinel.korenet.cloud";
                var bearerToken = _configuration["Sentinel:BearerToken"] ?? Environment.GetEnvironmentVariable("SENTINEL_BEARER");
                
                if (string.IsNullOrEmpty(bearerToken))
                {
                    _logger.LogWarning("Sentinel bearer token not configured");
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = "Sentinel bearer token not configured" 
                    };
                }
                
                var client = _httpClientFactory.CreateClient("Sentinel");
                client.BaseAddress = new Uri(sentinelBaseUrl);
                client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", bearerToken);
                client.Timeout = TimeSpan.FromSeconds(30);
                
                var payload = new
                {
                    persona = request.Persona,
                    query = request.Query,
                    context = request.Context
                };
                
                var content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json"
                );
                
                var response = await client.PostAsync("/api/persona/process", content);
                response.EnsureSuccessStatusCode();
                
                var responseBody = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseBody);
                
                await _auditTrail.LogAsync("OrchestrationSentinelProcessed", new
                {
                    persona = LogSanitizer.SanitizeForLog(request.Persona),
                    success = true
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = $"Sentinel {request.Persona} processed successfully",
                    Result = result
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "Sentinel API request failed");
                return new OrchestrationResult 
                { 
                    Success = false, 
                    Message = $"Sentinel API error: {ex.Message}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process Sentinel persona");
                return new OrchestrationResult { Success = false, Message = ex.Message };
            }
        }
    }
    
    public class SentinelRequest
    {
        public string Persona { get; set; }
        public string Query { get; set; }
        public Dictionary<string, object> Context { get; set; }
    }
    
    public class SentinelResponse
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public object Result { get; set; }
    }
}
