using System.Diagnostics;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;

namespace Watchdog.Module.Data;

public class DbMonitoringService : IMonitoringService
{
    private readonly ILogger<DbMonitoringService> _logger;
    private readonly HttpClient _httpClient;
    private readonly FabricDbContext _dbContext;
    private readonly SemaphoreSlim _dbLock = new(1, 1);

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

    public DbMonitoringService(ILogger<DbMonitoringService> logger, HttpClient httpClient, FabricDbContext dbContext)
    {
        _logger = logger;
        _httpClient = httpClient;
        _httpClient.Timeout = TimeSpan.FromSeconds(5);
        _dbContext = dbContext;
    }

    public async Task<SystemHealthReport> GetSystemHealthAsync()
    {
        var serviceStatuses = await GetAllServicesStatusAsync();
        
        var criticalDown = serviceStatuses.Count(s => s.Priority == "CRITICAL" && s.Status != "healthy");
        var overallHealth = criticalDown == 0 ? "healthy" : 
                           criticalDown <= 1 ? "degraded" : "unhealthy";

        var report = new SystemHealthReport
        {
            Timestamp = DateTime.UtcNow,
            OverallHealth = overallHealth,
            TotalServices = _services.Count,
            HealthyServices = serviceStatuses.Count(s => s.Status == "healthy"),
            DegradedServices = serviceStatuses.Count(s => s.Status == "degraded"),
            UnhealthyServices = serviceStatuses.Count(s => s.Status == "unhealthy"),
            Services = serviceStatuses
        };

        await _dbLock.WaitAsync();
        try
        {
            var snapshot = new WatchdogSystemHealthSnapshotEntity
            {
                OverallHealth = report.OverallHealth,
                TotalServices = report.TotalServices,
                HealthyServices = report.HealthyServices,
                DegradedServices = report.DegradedServices,
                UnhealthyServices = report.UnhealthyServices,
                SnapshotDataJson = JsonSerializer.Serialize(report),
                CreatedAt = DateTime.UtcNow
            };
            
            _dbContext.WatchdogSystemHealthSnapshots.Add(snapshot);
            await _dbContext.SaveChangesAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to save system health snapshot to database");
        }
        finally
        {
            _dbLock.Release();
        }

        return report;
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
                var message = response.IsSuccessStatusCode ? "OK" : $"HTTP {(int)response.StatusCode}";
                
                await UpdateMetricsAsync(service, stopwatch.ElapsedMilliseconds, status, message);

                return new ServiceStatus
                {
                    ServiceId = service.Id,
                    ServiceName = service.Name,
                    Status = status,
                    ResponseTime = (int)stopwatch.ElapsedMilliseconds,
                    Priority = service.Priority,
                    LastChecked = DateTime.UtcNow,
                    Message = message
                };
            }
            catch (Exception ex)
            {
                stopwatch.Stop();
                _logger.LogError(ex, "Health check failed for {ServiceName}", service.Name);
                
                await UpdateMetricsAsync(service, stopwatch.ElapsedMilliseconds, "unhealthy", ex.Message);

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
        var metrics = await _dbContext.WatchdogServiceMetrics.ToListAsync();
        
        return new MetricsSnapshot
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
        };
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

    private async Task UpdateMetricsAsync(MonitoredService service, long responseTime, string status, string message)
    {
        await _dbLock.WaitAsync();
        try
        {
            var metrics = await _dbContext.WatchdogServiceMetrics
                .FirstOrDefaultAsync(m => m.ServiceId == service.Id);

            if (metrics == null)
            {
                metrics = new WatchdogServiceMetricsEntity
                {
                    ServiceId = service.Id,
                    ServiceName = service.Name,
                    Endpoint = service.Endpoint,
                    Priority = service.Priority,
                    TotalChecks = 0,
                    SuccessfulChecks = 0,
                    FailedChecks = 0,
                    AverageResponseTime = 0,
                    CreatedAt = DateTime.UtcNow
                };
                _dbContext.WatchdogServiceMetrics.Add(metrics);
            }

            metrics.TotalChecks++;
            if (status == "healthy")
                metrics.SuccessfulChecks++;
            else
                metrics.FailedChecks++;

            metrics.AverageResponseTime = 
                ((metrics.AverageResponseTime * (metrics.TotalChecks - 1)) + responseTime) / metrics.TotalChecks;
            metrics.LastResponseTime = responseTime;
            metrics.LastStatus = status;
            metrics.LastChecked = DateTime.UtcNow;
            metrics.UpdatedAt = DateTime.UtcNow;

            var historyEntry = new WatchdogHealthCheckHistoryEntity
            {
                ServiceId = service.Id,
                Status = status,
                ResponseTime = responseTime,
                Message = message.Length > 1000 ? message.Substring(0, 1000) : message,
                CheckedAt = DateTime.UtcNow
            };
            _dbContext.WatchdogHealthCheckHistory.Add(historyEntry);

            await _dbContext.SaveChangesAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to update metrics for service {ServiceId}", service.Id);
        }
        finally
        {
            _dbLock.Release();
        }
    }
}
