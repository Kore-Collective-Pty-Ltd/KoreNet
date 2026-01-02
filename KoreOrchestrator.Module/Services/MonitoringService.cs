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

    public Task<MonitoringMetrics> GetServiceMetricsAsync(string serviceName)
    {
        _logger.LogError("PRODUCTION: GetServiceMetricsAsync requires real metrics collection integration");
        throw new InvalidOperationException($"Service metrics retrieval requires real metrics collection integration (Prometheus, Azure Monitor). No Random.Shared fake metrics generation allowed in production. ServiceName: {serviceName}");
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
