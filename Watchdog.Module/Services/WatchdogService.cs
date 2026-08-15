using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace Watchdog.Module.Services;

// NOTE: Watchdog.Module (parent namespace) hosts the local monitoring engine
// (IMonitoringService / MonitoringService) that this service reads from.

/// <summary>
/// PRODUCTION Watchdog Service
/// All methods require real Fabric.Data gRPC and monitoring infrastructure integration - no in-memory storage allowed
/// </summary>
public class WatchdogService : IWatchdogService
{
    private readonly ILogger<WatchdogService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly Watchdog.Module.IMonitoringService _monitoring;

    // PRODUCTION: In-memory storage removed - all data must come from real monitoring infrastructure
    // ConcurrentDictionary/ConcurrentBag storage patterns are NOT allowed in production

    public WatchdogService(ILogger<WatchdogService> logger, IHttpClientFactory httpClientFactory, Watchdog.Module.IMonitoringService monitoring)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _monitoring = monitoring;
    }

    public async Task<WatchdogStatus> GetWatchdogStatusAsync()
    {
        // The watchdog IS the source of truth for its own status. Reading it from the
        // local monitoring engine (IMonitoringService), which directly probes each
        // monitored service's /health endpoint. Previously this called back out to the
        // KoreNet API's /api/v1/watchdog/status, which routes right back to this endpoint
        // - a circular self-reference that always failed (#5888).
        _logger.LogInformation("Getting watchdog status from local monitoring engine");
        var report = await _monitoring.GetSystemHealthAsync();
        var version = System.Reflection.Assembly.GetExecutingAssembly().GetName().Version?.ToString() ?? "unknown";
        return new WatchdogStatus(
            Status: report.OverallHealth,
            TotalServices: report.TotalServices,
            HealthyServices: report.HealthyServices,
            DegradedServices: report.DegradedServices,
            UnhealthyServices: report.UnhealthyServices,
            ActiveAlerts: report.UnhealthyServices,
            LastCheck: report.Timestamp,
            Version: version);
    }

    public async Task<IEnumerable<MonitoredService>> GetMonitoredServicesAsync()
    {
        // Source monitored services from the local monitoring engine rather than calling
        // back out to the KoreNet API (circular self-reference, see #5888).
        _logger.LogInformation("Getting monitored services from local monitoring engine");
        var statuses = await _monitoring.GetAllServicesStatusAsync();
        return statuses.Select(s => new MonitoredService(
            ServiceId: s.ServiceId,
            Name: s.ServiceName,
            Endpoint: string.Empty,
            Status: s.Status,
            LastCheck: s.LastChecked,
            ConsecutiveFailures: 0,
            Config: new HealthCheckConfig(30, 5, 3, 1, Array.Empty<string>(), false, Array.Empty<string>()),
            Metadata: new Dictionary<string, string>
            {
                ["priority"] = s.Priority,
                ["responseTimeMs"] = s.ResponseTime.ToString(),
                ["message"] = s.Message
            })).ToList();
    }

    public async Task<bool> RegisterServiceAsync(ServiceRegistration registration)
    {
        _logger.LogInformation("Registering service {ServiceId}", registration.ServiceId);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.PostAsJsonAsync($"{watchdogEndpoint}/services/register", registration);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to register service {ServiceId}", registration.ServiceId);
            return false;
        }
    }

    public async Task<bool> DeregisterServiceAsync(string serviceId)
    {
        _logger.LogInformation("Deregistering service {ServiceId}", serviceId);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.DeleteAsync($"{watchdogEndpoint}/services/{serviceId}");
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to deregister service {ServiceId}", serviceId);
            return false;
        }
    }

    public async Task<ServiceHealth> CheckServiceHealthAsync(string serviceId)
    {
        _logger.LogInformation("Checking health for service {ServiceId}", serviceId);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{watchdogEndpoint}/services/{serviceId}/health");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var health = JsonSerializer.Deserialize<ServiceHealth>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                if (health != null) return health;
                _logger.LogError("Watchdog API returned 200 OK but response could not be deserialized to ServiceHealth for service {ServiceId}", serviceId);
            }
            else
            {
                _logger.LogError("Watchdog API returned {StatusCode} for health check of service {ServiceId}", response.StatusCode, serviceId);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to check health for service {ServiceId}", serviceId);
        }
        
        throw new InvalidOperationException($"Failed to retrieve health for service {serviceId} from watchdog API. Returning hardcoded HEALTHY is not allowed in production.");
    }

    public async Task<IEnumerable<ServiceHealth>> CheckAllServicesHealthAsync()
    {
        _logger.LogInformation("Checking health for all services");
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{watchdogEndpoint}/services/health");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var health = JsonSerializer.Deserialize<List<ServiceHealth>>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                return health ?? new List<ServiceHealth>();
            }
            _logger.LogError("Watchdog API returned {StatusCode} for service health", response.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to check health for all services");
        }
        
        throw new InvalidOperationException("Failed to retrieve service health from watchdog API.");
    }

    public async Task<bool> ConfigureHealthCheckAsync(string serviceId, HealthCheckConfig config)
    {
        _logger.LogInformation("Configuring health check for service {ServiceId}", serviceId);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.PutAsJsonAsync($"{watchdogEndpoint}/services/{serviceId}/config", config);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to configure health check for service {ServiceId}", serviceId);
            return false;
        }
    }

    public async Task<IEnumerable<WatchdogAlert>> GetActiveAlertsAsync()
    {
        _logger.LogInformation("Getting active alerts");
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{watchdogEndpoint}/alerts/active");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var alerts = JsonSerializer.Deserialize<List<WatchdogAlert>>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                return alerts ?? new List<WatchdogAlert>();
            }
            _logger.LogError("Watchdog API returned {StatusCode} for active alerts", response.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get active alerts");
        }
        
        throw new InvalidOperationException("Failed to retrieve active alerts from watchdog API.");
    }

    public async Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy)
    {
        _logger.LogInformation("Acknowledging alert {AlertId} by {AcknowledgedBy}", alertId, acknowledgedBy);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.PostAsJsonAsync($"{watchdogEndpoint}/alerts/{alertId}/acknowledge", new { acknowledgedBy });
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to acknowledge alert {AlertId}", alertId);
            return false;
        }
    }

    public async Task<bool> ResolveAlertAsync(string alertId, string resolution)
    {
        _logger.LogInformation("Resolving alert {AlertId}", alertId);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.PostAsJsonAsync($"{watchdogEndpoint}/alerts/{alertId}/resolve", new { resolution });
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to resolve alert {AlertId}", alertId);
            return false;
        }
    }

    public async Task<IEnumerable<WatchdogIncident>> GetIncidentHistoryAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting incident history from {From} to {To}", from, to);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{watchdogEndpoint}/incidents?from={from:O}&to={to:O}");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var incidents = JsonSerializer.Deserialize<List<WatchdogIncident>>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                return incidents ?? new List<WatchdogIncident>();
            }
            _logger.LogError("Watchdog API returned {StatusCode} for incidents", response.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get incident history");
        }
        
        throw new InvalidOperationException("Failed to retrieve incident history from watchdog API.");
    }

    public async Task<WatchdogMetrics> GetWatchdogMetricsAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting watchdog metrics from {From} to {To}", from, to);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{watchdogEndpoint}/metrics?from={from:O}&to={to:O}");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var metrics = JsonSerializer.Deserialize<WatchdogMetrics>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                if (metrics != null) return metrics;
                _logger.LogError("Watchdog API returned 200 OK but response could not be deserialized to WatchdogMetrics");
            }
            else
            {
                _logger.LogError("Watchdog API returned {StatusCode} for metrics", response.StatusCode);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get watchdog metrics");
        }
        
        throw new InvalidOperationException("Failed to retrieve watchdog metrics from API. Returning hardcoded empty metrics is not allowed in production.");
    }

    public async Task<bool> TriggerManualHealthCheckAsync(string serviceId)
    {
        _logger.LogInformation("Triggering manual health check for service {ServiceId}", serviceId);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.PostAsync($"{watchdogEndpoint}/services/{serviceId}/check", null);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trigger manual health check for service {ServiceId}", serviceId);
            return false;
        }
    }

    public async Task<IEnumerable<RecoveryAction>> GetRecoveryActionsAsync(string serviceId)
    {
        _logger.LogInformation("Getting recovery actions for service {ServiceId}", serviceId);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{watchdogEndpoint}/services/{serviceId}/recovery-actions");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var actions = JsonSerializer.Deserialize<List<RecoveryAction>>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                return actions ?? new List<RecoveryAction>();
            }
            _logger.LogError("Watchdog API returned {StatusCode} for recovery actions", response.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get recovery actions for service {ServiceId}", serviceId);
        }
        
        throw new InvalidOperationException($"Failed to retrieve recovery actions for service {serviceId} from watchdog API. No empty list fallback allowed in production.");
    }

    public async Task<bool> ExecuteRecoveryActionAsync(string serviceId, string actionId)
    {
        _logger.LogInformation("Executing recovery action {ActionId} for service {ServiceId}", actionId, serviceId);
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.PostAsync($"{watchdogEndpoint}/services/{serviceId}/recovery-actions/{actionId}/execute", null);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to execute recovery action {ActionId} for service {ServiceId}", actionId, serviceId);
            return false;
        }
    }
}
