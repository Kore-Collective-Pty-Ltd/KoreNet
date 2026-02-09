using System.Text.Json;
using Microsoft.Extensions.Configuration;

namespace SentinelMobileApp.Services;

public interface IMonitorService
{
    Task<MonitorStatusResponse> GetStatusAsync();
    Task<List<MonitorAlert>> GetAlertsAsync();
    Task<MonitorMetricsResponse> GetMetricsAsync();
    Task<MonitorConfigResult> CreateMonitorConfigAsync(MonitorConfigRequest request);
    Task<bool> AcknowledgeAlertAsync(Guid alertId, string acknowledgedBy);
    Task<bool> ResolveAlertAsync(Guid alertId, string resolvedBy);
}

public class MonitorService : IMonitorService
{
    private readonly HttpClient _httpClient;
    private readonly string _apiBaseUrl;

    public MonitorService(HttpClient httpClient, IConfiguration configuration)
    {
        _httpClient = httpClient;
        _apiBaseUrl = configuration["SentinelApi:BaseUrl"] 
            ?? Environment.GetEnvironmentVariable("SENTINEL_API_BASE_URL") 
            ?? "https://sentinelapi.korenet.cloud";
    }

    public async Task<MonitorStatusResponse> GetStatusAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_apiBaseUrl}/api/status");
            
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                return JsonSerializer.Deserialize<MonitorStatusResponse>(json, new JsonSerializerOptions 
                { 
                    PropertyNameCaseInsensitive = true 
                }) ?? new MonitorStatusResponse();
            }
            
            return new MonitorStatusResponse { HealthStatus = "Unknown" };
        }
        catch
        {
            return new MonitorStatusResponse { HealthStatus = "Error" };
        }
    }

    public async Task<List<MonitorAlert>> GetAlertsAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_apiBaseUrl}/api/alerts");
            
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                return JsonSerializer.Deserialize<List<MonitorAlert>>(json, new JsonSerializerOptions 
                { 
                    PropertyNameCaseInsensitive = true 
                }) ?? new List<MonitorAlert>();
            }
            
            return new List<MonitorAlert>(); // Production: empty list return
        }
        catch
        {
            return new List<MonitorAlert>(); // Production: empty list return
        }
    }

    public async Task<MonitorMetricsResponse> GetMetricsAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_apiBaseUrl}/api/metrics");
            
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                return JsonSerializer.Deserialize<MonitorMetricsResponse>(json, new JsonSerializerOptions 
                { 
                    PropertyNameCaseInsensitive = true 
                }) ?? new MonitorMetricsResponse();
            }
            
            return new MonitorMetricsResponse();
        }
        catch
        {
            return new MonitorMetricsResponse();
        }
    }

    public async Task<MonitorConfigResult> CreateMonitorConfigAsync(MonitorConfigRequest request)
    {
        try
        {
            var json = JsonSerializer.Serialize(request);
            var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var response = await _httpClient.PostAsync($"{_apiBaseUrl}/api/monitoring-cycle", content);
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadAsStringAsync();
                return new MonitorConfigResult 
                { 
                    Success = true, 
                    Message = "Monitor configuration created successfully",
                    Data = result 
                };
            }
            else
            {
                var error = await response.Content.ReadAsStringAsync();
                return new MonitorConfigResult 
                { 
                    Success = false, 
                    Message = $"API Error ({response.StatusCode}): {error}" 
                };
            }
        }
        catch (HttpRequestException ex)
        {
            return new MonitorConfigResult 
            { 
                Success = false, 
                Message = $"Network error: {ex.Message}" 
            };
        }
        catch (Exception ex)
        {
            return new MonitorConfigResult 
            { 
                Success = false, 
                Message = $"Monitor configuration failed: {ex.Message}" 
            };
        }
    }

    public async Task<bool> AcknowledgeAlertAsync(Guid alertId, string acknowledgedBy)
    {
        try
        {
            var response = await _httpClient.PostAsync(
                $"{_apiBaseUrl}/api/alerts/{alertId}/acknowledge?acknowledgedBy={Uri.EscapeDataString(acknowledgedBy)}", 
                null);
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    public async Task<bool> ResolveAlertAsync(Guid alertId, string resolvedBy)
    {
        try
        {
            var response = await _httpClient.PostAsync(
                $"{_apiBaseUrl}/api/alerts/{alertId}/resolve?resolvedBy={Uri.EscapeDataString(resolvedBy)}", 
                null);
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }
}

public class MonitorStatusResponse
{
    public Guid StateId { get; set; }
    public string CurrentMode { get; set; } = string.Empty;
    public string HealthStatus { get; set; } = string.Empty;
    public int ActiveAlerts { get; set; }
    public long TotalAlertsRaised { get; set; }
    public long TotalRecoveriesAttempted { get; set; }
    public long TotalRecoveriesSucceeded { get; set; }
    public long TotalRecoveriesFailed { get; set; }
    public DateTime Timestamp { get; set; }
    public bool LICKVerify { get; set; }
    public bool KRPTVerify { get; set; }
    public bool AutoRecover { get; set; }
}

public class MonitorAlert
{
    public Guid AlertId { get; set; }
    public string Condition { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime RaisedAt { get; set; }
    public DateTime? AcknowledgedAt { get; set; }
    public string? AcknowledgedBy { get; set; }
    public DateTime? ResolvedAt { get; set; }
    public string? ResolvedBy { get; set; }
    public string Description { get; set; } = string.Empty;
}

public class MonitorMetricsResponse
{
    public DateTime LastUpdated { get; set; }
    public long TotalEventsProcessed { get; set; }
    public long TotalAlertsRaised { get; set; }
    public long TotalRecoveriesAttempted { get; set; }
    public long TotalRecoveriesSucceeded { get; set; }
    public long TotalRecoveriesFailed { get; set; }
    public double AverageRecoveryTimeMs { get; set; }
    public int CurrentQueueDepth { get; set; }
    public double SystemHealthScore { get; set; }
}

public class MonitorConfigRequest
{
    public string Mode { get; set; } = "LiquidityMovementOversight";
    public bool Monitor { get; set; } = true;
    public bool AutoRecover { get; set; } = true;
    public bool LICKVerify { get; set; } = true;
    public bool KRPTVerify { get; set; } = true;
    public List<string> AlertOn { get; set; } = new();
    public int MonitoringIntervalMs { get; set; } = 5000;
    public int MaxRecoveryAttempts { get; set; } = 3;
}

public class MonitorConfigResult
{
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public string? Data { get; set; }
}
