using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Monitoring;

public interface IMonitoringService
{
    Task RecordMetricAsync(Models.MetricData metric, CancellationToken cancellationToken = default);
    Task RecordTraceAsync(Models.TraceData trace, CancellationToken cancellationToken = default);
    Task<Models.HealthCheckResult> PerformHealthCheckAsync(string serviceName, CancellationToken cancellationToken = default);
    Task<IEnumerable<Models.MetricData>> QueryMetricsAsync(Models.MetricQuery query, CancellationToken cancellationToken = default);
    Task<IEnumerable<Models.TraceData>> QueryTracesAsync(Models.TraceQuery query, CancellationToken cancellationToken = default);
    Task TriggerAlertAsync(AlertDefinition alert, CancellationToken cancellationToken = default);
    Task<Models.ServiceHealthStatus> GetServiceHealthAsync(string serviceName, CancellationToken cancellationToken = default);
    Task<Models.SystemHealthStatus> GetSystemHealthAsync(CancellationToken cancellationToken = default);
}

public class AlertDefinition
{
    public string AlertName { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
}
