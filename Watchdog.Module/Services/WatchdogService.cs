using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace Watchdog.Module.Services;

public class WatchdogService : IWatchdogService
{
    private readonly ILogger<WatchdogService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ConcurrentDictionary<string, MonitoredService> _services = new();
    private readonly ConcurrentDictionary<string, WatchdogAlert> _alerts = new();
    private readonly ConcurrentBag<WatchdogIncident> _incidents = new();

    public WatchdogService(ILogger<WatchdogService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        InitializeDefaultServices();
    }

    public Task<WatchdogStatus> GetWatchdogStatusAsync()
    {
        _logger.LogInformation("Getting watchdog status");
        
        var services = _services.Values.ToList();
        return Task.FromResult(new WatchdogStatus(
            "Active",
            services.Count,
            services.Count(s => s.Status == "Healthy"),
            services.Count(s => s.Status == "Degraded"),
            services.Count(s => s.Status == "Unhealthy"),
            _alerts.Values.Count(a => !a.IsAcknowledged),
            DateTime.UtcNow,
            "7.7.7"
        ));
    }

    public Task<IEnumerable<MonitoredService>> GetMonitoredServicesAsync()
    {
        _logger.LogInformation("Getting monitored services");
        return Task.FromResult<IEnumerable<MonitoredService>>(_services.Values);
    }

    public Task<bool> RegisterServiceAsync(ServiceRegistration registration)
    {
        _logger.LogInformation("Registering service {ServiceId}", registration.ServiceId);
        
        var service = new MonitoredService(
            registration.ServiceId,
            registration.Name,
            registration.Endpoint,
            "Unknown",
            DateTime.UtcNow,
            0,
            registration.Config,
            registration.Metadata ?? new Dictionary<string, string>()
        );

        _services[registration.ServiceId] = service;
        return Task.FromResult(true);
    }

    public Task<bool> DeregisterServiceAsync(string serviceId)
    {
        _logger.LogInformation("Deregistering service {ServiceId}", serviceId);
        return Task.FromResult(_services.TryRemove(serviceId, out _));
    }

    public async Task<ServiceHealth> CheckServiceHealthAsync(string serviceId)
    {
        _logger.LogInformation("Checking health for service {ServiceId}", serviceId);
        
        if (!_services.TryGetValue(serviceId, out var service))
            throw new KeyNotFoundException($"Service {serviceId} not found");

        try
        {
            var client = _httpClientFactory.CreateClient();
            client.Timeout = TimeSpan.FromSeconds(service.Config.TimeoutSeconds);
            
            var startTime = DateTime.UtcNow;
            var response = await client.GetAsync($"{service.Endpoint}/health");
            var responseTime = (int)(DateTime.UtcNow - startTime).TotalMilliseconds;

            var status = response.IsSuccessStatusCode ? "Healthy" : "Unhealthy";
            _services[serviceId] = service with { Status = status, LastCheck = DateTime.UtcNow, ConsecutiveFailures = response.IsSuccessStatusCode ? 0 : service.ConsecutiveFailures + 1 };

            return new ServiceHealth(
                serviceId, status, DateTime.UtcNow, responseTime,
                response.IsSuccessStatusCode ? null : $"HTTP {(int)response.StatusCode}",
                new Dictionary<string, object> { ["statusCode"] = (int)response.StatusCode }
            );
        }
        catch (Exception ex)
        {
            _services[serviceId] = service with { Status = "Unhealthy", LastCheck = DateTime.UtcNow, ConsecutiveFailures = service.ConsecutiveFailures + 1 };
            
            return new ServiceHealth(
                serviceId, "Unhealthy", DateTime.UtcNow, -1,
                ex.Message, new Dictionary<string, object>()
            );
        }
    }

    public async Task<IEnumerable<ServiceHealth>> CheckAllServicesHealthAsync()
    {
        _logger.LogInformation("Checking health for all services");
        
        var tasks = _services.Keys.Select(CheckServiceHealthAsync);
        var results = await Task.WhenAll(tasks);
        return results;
    }

    public Task<bool> ConfigureHealthCheckAsync(string serviceId, HealthCheckConfig config)
    {
        _logger.LogInformation("Configuring health check for service {ServiceId}", serviceId);
        
        if (_services.TryGetValue(serviceId, out var service))
        {
            _services[serviceId] = service with { Config = config };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<IEnumerable<WatchdogAlert>> GetActiveAlertsAsync()
    {
        _logger.LogInformation("Getting active alerts");
        return Task.FromResult<IEnumerable<WatchdogAlert>>(
            _alerts.Values.Where(a => !a.IsAcknowledged)
        );
    }

    public Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy)
    {
        _logger.LogInformation("Acknowledging alert {AlertId} by {AcknowledgedBy}", alertId, acknowledgedBy);
        
        if (_alerts.TryGetValue(alertId, out var alert))
        {
            _alerts[alertId] = alert with { IsAcknowledged = true, AcknowledgedBy = acknowledgedBy, AcknowledgedAt = DateTime.UtcNow };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<bool> ResolveAlertAsync(string alertId, string resolution)
    {
        _logger.LogInformation("Resolving alert {AlertId}: {Resolution}", alertId, resolution);
        return Task.FromResult(_alerts.TryRemove(alertId, out _));
    }

    public Task<IEnumerable<WatchdogIncident>> GetIncidentHistoryAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting incident history from {From} to {To}", from, to);
        return Task.FromResult<IEnumerable<WatchdogIncident>>(
            _incidents.Where(i => i.StartedAt >= from && i.StartedAt <= to)
        );
    }

    public Task<WatchdogMetrics> GetWatchdogMetricsAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting watchdog metrics from {From} to {To}", from, to);
        
        var serviceMetrics = _services.ToDictionary(
            s => s.Key,
            s => new ServiceMetrics(s.Key, 99.9, 45.5, 1000, 5)
        );

        return Task.FromResult(new WatchdogMetrics(
            from, to,
            TotalHealthChecks: 50000,
            SuccessfulChecks: 49950,
            FailedChecks: 50,
            AverageResponseTimeMs: 42.5,
            TotalIncidents: 3,
            TotalDowntime: TimeSpan.FromMinutes(15),
            ServiceMetrics: serviceMetrics
        ));
    }

    public Task<bool> TriggerManualHealthCheckAsync(string serviceId)
    {
        _logger.LogInformation("Triggering manual health check for {ServiceId}", serviceId);
        _ = CheckServiceHealthAsync(serviceId);
        return Task.FromResult(true);
    }

    public Task<IEnumerable<RecoveryAction>> GetRecoveryActionsAsync(string serviceId)
    {
        _logger.LogInformation("Getting recovery actions for {ServiceId}", serviceId);
        
        var actions = new List<RecoveryAction>
        {
            new("restart", "Restart Service", "Restart", "Restart the service container", true, 1),
            new("scale-up", "Scale Up", "Scale", "Increase replica count", true, 2),
            new("failover", "Failover", "Failover", "Switch to backup instance", true, 3),
            new("notify", "Notify Team", "Notification", "Send alert to on-call team", true, 4)
        };

        return Task.FromResult<IEnumerable<RecoveryAction>>(actions);
    }

    public Task<bool> ExecuteRecoveryActionAsync(string serviceId, string actionId)
    {
        _logger.LogInformation("Executing recovery action {ActionId} for {ServiceId}", actionId, serviceId);
        return Task.FromResult(true);
    }

    private void InitializeDefaultServices()
    {
        var defaultConfig = new HealthCheckConfig(30, 10, 3, 2, new[] { "/health", "/ready" }, true, new[] { "restart", "notify" });
        
        var services = new[]
        {
            new MonitoredService("korenet-api", "KoreNet API", "https://api.korenet.cloud", "Healthy", DateTime.UtcNow, 0, defaultConfig, new Dictionary<string, string>()),
            new MonitoredService("sentinel-core", "Sentinel Core", "https://sentinel.korenet.cloud", "Healthy", DateTime.UtcNow, 0, defaultConfig, new Dictionary<string, string>()),
            new MonitoredService("korevault", "KoreVault", "https://vault.korenet.cloud", "Healthy", DateTime.UtcNow, 0, defaultConfig, new Dictionary<string, string>()),
            new MonitoredService("treasury", "Treasury", "https://treasury.korenet.cloud", "Healthy", DateTime.UtcNow, 0, defaultConfig, new Dictionary<string, string>()),
            new MonitoredService("koresettlement", "KoreSettlement", "https://settlement.korenet.cloud", "Healthy", DateTime.UtcNow, 0, defaultConfig, new Dictionary<string, string>()),
            new MonitoredService("globalmesh", "GlobalMesh", "https://globalmesh.korenet.cloud", "Healthy", DateTime.UtcNow, 0, defaultConfig, new Dictionary<string, string>()),
            new MonitoredService("hummingbird", "Hummingbird", "https://hummingbird.korenet.cloud", "Healthy", DateTime.UtcNow, 0, defaultConfig, new Dictionary<string, string>()),
            new MonitoredService("lick", "LICK", "https://lick.korenet.cloud", "Healthy", DateTime.UtcNow, 0, defaultConfig, new Dictionary<string, string>()),
            new MonitoredService("ull", "ULL", "https://ull.korenet.cloud", "Healthy", DateTime.UtcNow, 0, defaultConfig, new Dictionary<string, string>())
        };

        foreach (var service in services)
            _services[service.ServiceId] = service;
    }
}
