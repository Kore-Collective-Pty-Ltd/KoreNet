using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public interface IMonitoringService
{
    Task<MonitoringMetrics> GetServiceMetricsAsync(string serviceName);
    Task RecordOrchestrationMetricsAsync(OrchestrationRequest request, OrchestrationResponse response, CancellationToken cancellationToken = default);
}

public class MonitoringService : IMonitoringService
{
    private readonly ILogger<MonitoringService> _logger;

    public MonitoringService(ILogger<MonitoringService> logger)
    {
        _logger = logger;
    }

    public async Task<MonitoringMetrics> GetServiceMetricsAsync(string serviceName)
    {
        var metrics = new MonitoringMetrics
        {
            ServiceName = serviceName,
            Health = "Healthy"
        };

        metrics.Metrics["requestsPerSecond"] = Random.Shared.Next(100, 1000);
        metrics.Metrics["averageLatency"] = Random.Shared.Next(10, 100);
        metrics.Metrics["errorRate"] = Random.Shared.NextDouble() * 0.01;
        metrics.Metrics["cpuUsage"] = Random.Shared.Next(20, 80);
        metrics.Metrics["memoryUsage"] = Random.Shared.Next(30, 70);

        return metrics;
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
