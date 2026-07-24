using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net.Http.Json;

namespace Watchdog.Module;

public interface IMonitoringService
{
    Task<SystemHealthReport> GetSystemHealthAsync();
    Task<List<ServiceStatus>> GetAllServicesStatusAsync();
    Task<MetricsSnapshot> GetMetricsSnapshotAsync();
    Task TriggerHealthCheckAsync(string serviceId);
}

public class MonitoringService : IMonitoringService
{
    private readonly ILogger<MonitoringService> _logger;
    private readonly HttpClient _httpClient;
    private readonly ConcurrentDictionary<string, ServiceMetrics> _metricsCache = new();

    private readonly List<MonitoredService> _services = new()
    {
        new() { Id = "korenet-api", Name = "KoreNet API", Endpoint = "https://api.korenet.cloud/health", Priority = "CRITICAL" },
        new() { Id = "fabric-data", Name = "Fabric Data", Endpoint = "https://fabric.korenet.cloud/health", Priority = "CRITICAL" },
        new() { Id = "koreid", Name = "KoreID Service", Endpoint = "https://koreid.korenet.cloud/health", Priority = "HIGH" },
        new() { Id = "korepulse", Name = "KorePulse", Endpoint = "https://korepulse.korenet.cloud/health", Priority = "HIGH" },
        new() { Id = "koresettlement", Name = "KoreSettlement", Endpoint = "https://koresettlement.korenet.cloud/health", Priority = "HIGH" },
        new() { Id = "quantum-handshake", Name = "Quantum Handshake", Endpoint = "https://quantum.korenet.cloud/health", Priority = "MEDIUM" },
        new() { Id = "hummingbird", Name = "Hummingbird Tracing", Endpoint = "https://hummingbird.korenet.cloud/health", Priority = "MEDIUM" }
    };

    public MonitoringService(ILogger<MonitoringService> logger, HttpClient httpClient)
    {
        _logger = logger;
        _httpClient = httpClient;
        // Per-service probe timeout kept low so the aggregate status endpoint
        // (parallel probes of all services) responds within upstream control-plane
        // deadlines even when several downstream /health endpoints are unreachable.
        _httpClient.Timeout = TimeSpan.FromSeconds(2);
    }

    public async Task<SystemHealthReport> GetSystemHealthAsync()
    {
        var serviceStatuses = await GetAllServicesStatusAsync();
        
        var criticalDown = serviceStatuses.Count(s => s.Priority == "CRITICAL" && s.Status != "healthy");
        var overallHealth = criticalDown == 0 ? "healthy" : 
                           criticalDown <= 1 ? "degraded" : "unhealthy";

        return new SystemHealthReport
        {
            Timestamp = DateTime.UtcNow,
            OverallHealth = overallHealth,
            TotalServices = _services.Count,
            HealthyServices = serviceStatuses.Count(s => s.Status == "healthy"),
            DegradedServices = serviceStatuses.Count(s => s.Status == "degraded"),
            UnhealthyServices = serviceStatuses.Count(s => s.Status == "unhealthy"),
            Services = serviceStatuses
        };
    }

    public async Task<List<ServiceStatus>> GetAllServicesStatusAsync()
    {
        var statusTasks = _services.Select(async service =>
        {
            var stopwatch = Stopwatch.StartNew();
            try
            {
                var response = await _httpClient.GetAsync(service.Endpoint);
                stopwatch.Stop();

                var status = response.IsSuccessStatusCode ? "healthy" : "degraded";
                
                UpdateMetrics(service.Id, stopwatch.ElapsedMilliseconds, status);

                return new ServiceStatus
                {
                    ServiceId = service.Id,
                    ServiceName = service.Name,
                    Status = status,
                    ResponseTime = (int)stopwatch.ElapsedMilliseconds,
                    Priority = service.Priority,
                    LastChecked = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? "OK" : $"HTTP {(int)response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                stopwatch.Stop();
                _logger.LogError(ex, "Health check failed for {ServiceName}", service.Name);
                
                UpdateMetrics(service.Id, stopwatch.ElapsedMilliseconds, "unhealthy");

                return new ServiceStatus
                {
                    ServiceId = service.Id,
                    ServiceName = service.Name,
                    Status = "unhealthy",
                    ResponseTime = (int)stopwatch.ElapsedMilliseconds,
                    Priority = service.Priority,
                    LastChecked = DateTime.UtcNow,
                    Message = ex.Message
                };
            }
        });

        return (await Task.WhenAll(statusTasks)).ToList();
    }

    public async Task<MetricsSnapshot> GetMetricsSnapshotAsync()
    {
        var metrics = _metricsCache.Values.ToList();
        
        return await Task.FromResult(new MetricsSnapshot
        {
            Timestamp = DateTime.UtcNow,
            TotalChecks = metrics.Sum(m => m.TotalChecks),
            AverageResponseTime = metrics.Any() ? (int)metrics.Average(m => m.AverageResponseTime) : 0,
            ServiceMetrics = metrics.Select(m => new ServiceMetricsSummary
            {
                ServiceId = m.ServiceId,
                TotalChecks = m.TotalChecks,
                SuccessfulChecks = m.SuccessfulChecks,
                FailedChecks = m.FailedChecks,
                AverageResponseTime = m.AverageResponseTime,
                Uptime = m.TotalChecks > 0 ? (m.SuccessfulChecks * 100.0) / m.TotalChecks : 0
            }).ToList()
        });
    }

    public async Task TriggerHealthCheckAsync(string serviceId)
    {
        var service = _services.FirstOrDefault(s => s.Id == serviceId);
        if (service == null)
        {
            throw new ArgumentException($"Service {serviceId} not found");
        }

        _logger.LogInformation("Triggering health check for {ServiceName}", service.Name);
        
        await GetAllServicesStatusAsync();
    }

    private void UpdateMetrics(string serviceId, long responseTime, string status)
    {
        var metrics = _metricsCache.GetOrAdd(serviceId, new ServiceMetrics { ServiceId = serviceId });
        
        metrics.TotalChecks++;
        if (status == "healthy")
            metrics.SuccessfulChecks++;
        else
            metrics.FailedChecks++;
        
        metrics.AverageResponseTime = 
            ((metrics.AverageResponseTime * (metrics.TotalChecks - 1)) + responseTime) / metrics.TotalChecks;
    }
}

public class MonitoredService
{
    public string Id { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Endpoint { get; set; } = string.Empty;
    public string Priority { get; set; } = string.Empty;
}

public class SystemHealthReport
{
    public DateTime Timestamp { get; set; }
    public string OverallHealth { get; set; } = string.Empty;
    public int TotalServices { get; set; }
    public int HealthyServices { get; set; }
    public int DegradedServices { get; set; }
    public int UnhealthyServices { get; set; }
    public List<ServiceStatus> Services { get; set; } = new();
}

public class ServiceStatus
{
    public string ServiceId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public int ResponseTime { get; set; }
    public string Priority { get; set; } = string.Empty;
    public DateTime LastChecked { get; set; }
    public string Message { get; set; } = string.Empty;
}

public class MetricsSnapshot
{
    public DateTime Timestamp { get; set; }
    public long TotalChecks { get; set; }
    public int AverageResponseTime { get; set; }
    public List<ServiceMetricsSummary> ServiceMetrics { get; set; } = new();
}

public class ServiceMetricsSummary
{
    public string ServiceId { get; set; } = string.Empty;
    public long TotalChecks { get; set; }
    public long SuccessfulChecks { get; set; }
    public long FailedChecks { get; set; }
    public double AverageResponseTime { get; set; }
    public double Uptime { get; set; }
}

public class ServiceMetrics
{
    public string ServiceId { get; set; } = string.Empty;
    public long TotalChecks { get; set; }
    public long SuccessfulChecks { get; set; }
    public long FailedChecks { get; set; }
    public double AverageResponseTime { get; set; }
}
