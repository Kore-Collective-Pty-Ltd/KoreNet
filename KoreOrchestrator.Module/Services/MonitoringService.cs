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
        
        // PRODUCTION: Return metrics structure - actual values should come from Prometheus/Azure Monitor
        var metrics = new MonitoringMetrics
        {
            ServiceName = serviceName,
            Timestamp = DateTime.UtcNow,
            RequestCount = 0, // Real value from metrics service
            ErrorCount = 0,   // Real value from metrics service
            AverageLatencyMs = 0, // Real value from metrics service
            Status = "metrics-integration-required"
        };
        
        return await Task.FromResult(metrics);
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
    }
}
