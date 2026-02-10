using System.Text.Json;
using Microsoft.Extensions.Configuration;
using System.Security.Cryptography;

namespace SentinelMobileApp.Services;

public interface ISentinelEventService
{
    Task<SentinelEventResult> SubmitEventAsync(SentinelEventRequest request);
    Task<List<SentinelAnomaly>> GetAnomaliesAsync(int hours = 24);
    Task<SystemHealthResponse> GetSystemHealthAsync();
}

public class SentinelEventService : ISentinelEventService
{
    private readonly HttpClient _httpClient;
    private readonly string _apiBaseUrl;

    public SentinelEventService(HttpClient httpClient, IConfiguration configuration)
    {
        _httpClient = httpClient;
        _apiBaseUrl = configuration["SentinelApi:BaseUrl"] 
            ?? Environment.GetEnvironmentVariable("SENTINEL_API_BASE_URL") 
            ?? "https://sentinelapi.korenet.cloud";
    }

    public async Task<SentinelEventResult> SubmitEventAsync(SentinelEventRequest request)
    {
        try
        {
            var json = JsonSerializer.Serialize(request);
            var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var response = await _httpClient.PostAsync($"{_apiBaseUrl}/api/observe", content);
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadAsStringAsync();
                return new SentinelEventResult 
                { 
                    Success = true, 
                    Message = "Event submitted successfully",
                    Data = result 
                };
            }
            else
            {
                var error = await response.Content.ReadAsStringAsync();
                return new SentinelEventResult 
                { 
                    Success = false, 
                    Message = $"API Error ({response.StatusCode}): {error}" 
                };
            }
        }
        catch (HttpRequestException ex)
        {
            return new SentinelEventResult 
            { 
                Success = false, 
                Message = $"Network error: {ex.Message}" 
            };
        }
        catch (Exception ex)
        {
            return new SentinelEventResult 
            { 
                Success = false, 
                Message = $"Event submission failed: {ex.Message}" 
            };
        }
    }

    public async Task<List<SentinelAnomaly>> GetAnomaliesAsync(int hours = 24)
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_apiBaseUrl}/api/monitoring/anomalies?hours={hours}");
            
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<AnomalyResponse>(json, new JsonSerializerOptions 
                { 
                    PropertyNameCaseInsensitive = true 
                });
                return result?.Anomalies ?? new List<SentinelAnomaly>();
            }
            
            return new List<SentinelAnomaly>(); // Production: empty list return
        }
        catch
        {
            return new List<SentinelAnomaly>(); // Production: empty list return
        }
    }

    public async Task<SystemHealthResponse> GetSystemHealthAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_apiBaseUrl}/api/monitoring/health");
            
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                return JsonSerializer.Deserialize<SystemHealthResponse>(json, new JsonSerializerOptions 
                { 
                    PropertyNameCaseInsensitive = true 
                }) ?? new SystemHealthResponse();
            }
            
            return new SystemHealthResponse { Status = "Unknown" };
        }
        catch
        {
            return new SystemHealthResponse { Status = "Error" };
        }
    }
}

public class SentinelEventRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // No new Guid(RandomNumberGenerator.GetBytes(16)) IDs allowed in production
    public string OperationId { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public string? VaultId { get; set; }
    public string? TransactionId { get; set; }
    public string? CorrelationId { get; set; }
    public Dictionary<string, object> Context { get; set; } = new();
    public bool RequireLICKVerification { get; set; } = true;
    public bool RequireKRPTVerification { get; set; } = true;
}

public class SentinelEventResult
{
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public string? Data { get; set; }
}

public class SentinelAnomaly
{
    public string Type { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public double Severity { get; set; }
    public DateTime DetectedAt { get; set; }
}

public class AnomalyResponse
{
    public string TimeRange { get; set; } = string.Empty;
    public int TotalAnomalies { get; set; }
    public List<SentinelAnomaly> Anomalies { get; set; } = new();
}

public class SystemHealthResponse
{
    public string Status { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Version { get; set; } = string.Empty;
    public string Environment { get; set; } = string.Empty;
}
