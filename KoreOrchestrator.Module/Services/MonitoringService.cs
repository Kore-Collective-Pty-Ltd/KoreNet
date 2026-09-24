using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public interface IMonitoringService
{
    Task<MonitoringMetrics> GetServiceMetricsAsync(string serviceName);
    Task RecordOrchestrationMetricsAsync(OrchestrationRequest request, OrchestrationResponse response, CancellationToken cancellationToken = default);
}

/// <summary>
/// PRODUCTION Monitoring Service
/// All methods require real metrics collection integration - no Random.Shared fake metrics allowed
/// </summary>
public class MonitoringService : IMonitoringService
{
    private readonly ILogger<MonitoringService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    public MonitoringService(ILogger<MonitoringService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<MonitoringMetrics> GetServiceMetricsAsync(string serviceName)
    {
        _logger.LogInformation("Fetching metrics for service: {ServiceName}", serviceName);
        
        var metricsEndpoint = Environment.GetEnvironmentVariable("KORENET_METRICS_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/metrics";
        
        try
        {
            var client = _httpClientFactory.CreateClient("MetricsClient");
            using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(10));
            var response = await client.GetAsync(
                $"{metricsEndpoint}/service/{serviceName}/summary",
                cts.Token);
            
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, System.Text.Json.JsonElement>>(json);
                
                if (data != null)
                {
                    return new MonitoringMetrics
                    {
                        ServiceName = serviceName,
                        Timestamp = DateTime.UtcNow,
                        RequestCount = data.ContainsKey("request_count") ? (int)data["request_count"].GetInt64() : 0,
                        ErrorCount = data.ContainsKey("error_count") ? (int)data["error_count"].GetInt64() : 0,
                        AverageLatencyMs = data.ContainsKey("avg_latency_ms") ? data["avg_latency_ms"].GetDouble() : 0,
                        Status = data.ContainsKey("status") ? data["status"].GetString() ?? "UNKNOWN" : "UNKNOWN"
                    };
                }
            }
            
            _logger.LogWarning(
                "Metrics endpoint returned {StatusCode} for service {ServiceName}",
                response.StatusCode, serviceName);
        }
        catch (TaskCanceledException)
        {
            _logger.LogWarning("Metrics request timed out for service {ServiceName}", serviceName);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "Failed to fetch metrics for service {ServiceName}", serviceName);
        }
        
        return new MonitoringMetrics
        {
            ServiceName = serviceName,
            Timestamp = DateTime.UtcNow,
            RequestCount = 0,
            ErrorCount = 0,
            AverageLatencyMs = 0,
            Status = "METRICS_ENDPOINT_UNAVAILABLE"
        };
    }

    public async Task RecordOrchestrationMetricsAsync(
        OrchestrationRequest request, 
        OrchestrationResponse response, 
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation(
            "Orchestration {RequestId}: Success={Success}, Level={Level}, Personas={PersonaCount}, Duration={Duration}ms",
            request.RequestId,
            response.Success,
            request.Level,
            response.PersonaResponses.Count,
            response.ProcessingTime.TotalMilliseconds);
        
        var metricsEndpoint = Environment.GetEnvironmentVariable("KORENET_METRICS_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/metrics";
        
        try
        {
            var client = _httpClientFactory.CreateClient("MetricsClient");
            var payload = new Dictionary<string, object>
            {
                { "request_id", request.RequestId },
                { "success", response.Success },
                { "level", request.Level },
                { "persona_count", response.PersonaResponses.Count },
                { "duration_ms", response.ProcessingTime.TotalMilliseconds },
                { "timestamp", DateTime.UtcNow.ToString("O") }
            };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
            await client.PostAsync(
                $"{metricsEndpoint}/orchestration/record", content, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to persist orchestration metrics for {RequestId}", request.RequestId);
        }
    }
}
