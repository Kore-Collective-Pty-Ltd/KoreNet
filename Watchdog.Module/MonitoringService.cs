using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net.Http.Json;
using System.Threading;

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

    // Cached status snapshot refreshed by a background timer. The aggregate status
    // endpoint serves this snapshot instantly instead of blocking on live probes,
    // so its latency stays well under upstream control-plane / MCP client deadlines
    // even when several downstream /health endpoints are unreachable.
    private volatile List<ServiceStatus> _cachedStatuses = new();
    private DateTime _lastRefreshUtc = DateTime.MinValue;
    private readonly SemaphoreSlim _refreshLock = new(1, 1);
    private readonly System.Threading.Timer _refreshTimer;
    private static readonly TimeSpan RefreshInterval = TimeSpan.FromSeconds(15);
    private static readonly TimeSpan StalenessWindow = TimeSpan.FromSeconds(60);

    private readonly List<MonitoredService> _services = new()
    {
        new() { Id = "korenet-api", Name = "KoreNet API", Endpoint = "https://api.korenet.cloud/health", Priority = "CRITICAL" },
        new() { Id = "fabric-data", Name = "Fabric Data", Endpoint = "https://fabric.korenet.cloud/health", Priority = "CRITICAL" },
        new() { Id = "koreid", Name = "KoreID Service", Endpoint = "https://koreid.korenet.cloud/health", Priority = "HIGH" },
        new() { Id = "korepulse", Name = "KorePulse", Endpoint = "https://korepulse.korenet.cloud/health", Priority = "HIGH" },
        new() { Id = "koresettlement", Name = "KoreSettlement", Endpoint = "https://koresettlement.korenet.cloud/health", Priority = "HIGH" },
        new() { Id = "quantum-handshake", Name = "Quantum Handshake", Endpoint = "https://quantum-handshake.korenet.cloud/health", Priority = "MEDIUM" },
        new() { Id = "hummingbird", Name = "Hummingbird Tracing", Endpoint = "https://hummingbird.korenet.cloud/health", Priority = "MEDIUM" }
    };

    public MonitoringService(ILogger<MonitoringService> logger, HttpClient httpClient)
    {
        _logger = logger;
        _httpClient = httpClient;
        // Per-service probe timeout kept low so a single background refresh cycle
        // completes quickly even when several downstream /health endpoints are
        // unreachable (each unreachable probe costs at most this timeout).
        _httpClient.Timeout = TimeSpan.FromSeconds(2);

        // Warm the cache immediately, then keep it fresh in the background. Serving
        // requests from this snapshot keeps the status endpoint fast (sub-100ms) and
        // deterministic regardless of downstream health-endpoint availability.
        _refreshTimer = new System.Threading.Timer(_ => _ = RefreshCacheAsync(), null, TimeSpan.Zero, RefreshInterval);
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
        // Serve the cached snapshot when it is fresh. Only probe synchronously when
        // the cache is cold (first call after startup) or stale.
        if (_cachedStatuses.Count > 0 && DateTime.UtcNow - _lastRefreshUtc < StalenessWindow)
        {
            return _cachedStatuses;
        }

        await RefreshCacheAsync(waitForLock: true);
        return _cachedStatuses;
    }

    private async Task RefreshCacheAsync(bool waitForLock = false)
    {
        // Background refreshes skip if one is already running; a cold/stale caller
        // waits so it gets a real snapshot.
        if (waitForLock)
        {
            await _refreshLock.WaitAsync();
        }
        else if (!await _refreshLock.WaitAsync(0))
        {
            return;
        }

        try
        {
            // Double-check: another refresh may have populated a fresh snapshot while
            // we waited for the lock.
            if (_cachedStatuses.Count > 0 && DateTime.UtcNow - _lastRefreshUtc < StalenessWindow)
            {
                return;
            }

            var statuses = await ProbeAllServicesAsync();
            _cachedStatuses = statuses;
            _lastRefreshUtc = DateTime.UtcNow;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Health-check refresh failed");
        }
        finally
        {
            _refreshLock.Release();
        }
    }

    private async Task<List<ServiceStatus>> ProbeAllServicesAsync()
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

        await RefreshCacheAsync(waitForLock: true);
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
