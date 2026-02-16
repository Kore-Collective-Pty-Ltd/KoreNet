using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace Watchdog.Module.Services;

/// <summary>
/// PRODUCTION Watchdog Service
/// All methods require real Fabric.Data gRPC and monitoring infrastructure integration - no in-memory storage allowed
/// </summary>
public class WatchdogService : IWatchdogService
{
    private readonly ILogger<WatchdogService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    // PRODUCTION: In-memory storage removed - all data must come from real monitoring infrastructure
    // ConcurrentDictionary/ConcurrentBag storage patterns are NOT allowed in production

    public WatchdogService(ILogger<WatchdogService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<WatchdogStatus> GetWatchdogStatusAsync()
    {
        _logger.LogInformation("Getting watchdog status");
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{watchdogEndpoint}/status");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var status = JsonSerializer.Deserialize<WatchdogStatus>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                if (status != null) return status;
                _logger.LogError("Watchdog API returned 200 OK but response could not be deserialized to WatchdogStatus");
            }
            else
            {
                _logger.LogError("Watchdog API returned {StatusCode} for status check", response.StatusCode);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get watchdog status from API");
        }
        
        throw new InvalidOperationException("Failed to retrieve watchdog status from API. Returning hardcoded HEALTHY is not allowed in production.");
    }

    public async Task<IEnumerable<MonitoredService>> GetMonitoredServicesAsync()
    {
        _logger.LogInformation("Getting monitored services");
        var watchdogEndpoint = Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/watchdog";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{watchdogEndpoint}/services");
            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync();
                var services = JsonSerializer.Deserialize<List<MonitoredService>>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                return services ?? new List<MonitoredService>();
            }
            _logger.LogError("Watchdog API returned {StatusCode} for monitored services", response.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get monitored services from API");
        }
        
        throw new InvalidOperationException("Failed to retrieve monitored services from watchdog API. No empty list fallback allowed in production.");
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
        
        throw new InvalidOperationException("Failed to retrieve service health from watchdog API. No empty list fallback allowed in production.");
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
        
        throw new InvalidOperationException("Failed to retrieve active alerts from watchdog API. No empty list fallback allowed in production.");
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
        
        throw new InvalidOperationException("Failed to retrieve incident history from watchdog API. No empty list fallback allowed in production.");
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
