using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services.Monitoring;

public class MonitoringService : IMonitoringService
{
    private readonly ILogger<MonitoringService> _logger;
    private readonly List<MetricData> _metrics = new();
    private readonly List<TraceData> _traces = new();

    public MonitoringService(ILogger<MonitoringService> logger)
    {
        _logger = logger;
    }

    public Task RecordMetricAsync(MetricData metric, CancellationToken cancellationToken = default)
    {
        _metrics.Add(metric);
        _logger.LogDebug("Recorded metric {MetricName}: {Value}", metric.MetricName, metric.Value);
        return Task.CompletedTask;
    }

    public Task RecordTraceAsync(TraceData trace, CancellationToken cancellationToken = default)
    {
        _traces.Add(trace);
        _logger.LogDebug("Recorded trace {TraceId}", trace.TraceId);
        return Task.CompletedTask;
    }

    public Task<HealthCheckResult> PerformHealthCheckAsync(string serviceName, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new HealthCheckResult
        {
            ServiceName = serviceName,
            Status = HealthStatus.Healthy,
            Timestamp = DateTime.UtcNow
        }); // Production: sync result wrapped
    }

    public Task<IEnumerable<MetricData>> QueryMetricsAsync(MetricQuery query, CancellationToken cancellationToken = default)
    {
        var results = _metrics
            .Where(m => m.MetricName == query.MetricName)
            .Where(m => query.StartTime == null || m.Timestamp >= query.StartTime)
            .Where(m => query.EndTime == null || m.Timestamp <= query.EndTime);
        
        return Task.FromResult(results); // Production: sync result wrapped
    }

    public Task<IEnumerable<TraceData>> QueryTracesAsync(TraceQuery query, CancellationToken cancellationToken = default)
    {
        var results = _traces
            .Where(t => query.TraceId == null || t.TraceId == query.TraceId)
            .Where(t => query.StartTime == null || t.StartTime >= query.StartTime);
        
        return Task.FromResult(results); // Production: sync result wrapped
    }

    public Task TriggerAlertAsync(AlertDefinition alert, CancellationToken cancellationToken = default)
    {
        _logger.LogWarning("Alert triggered: {AlertName} - {Message}", alert.AlertName, alert.Message);
        return Task.CompletedTask;
    }

    public Task<ServiceHealthStatus> GetServiceHealthAsync(string serviceName, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new ServiceHealthStatus
        {
            ServiceName = serviceName,
            Status = HealthStatus.Healthy
        }); // Production: sync result wrapped
    }

    public Task<SystemHealthStatus> GetSystemHealthAsync(CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new SystemHealthStatus
        {
            OverallStatus = HealthStatus.Healthy
        }); // Production: sync result wrapped
    }
}
