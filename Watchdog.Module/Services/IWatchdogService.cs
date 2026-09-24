namespace Watchdog.Module.Services;

public interface IWatchdogService
{
    Task<WatchdogStatus> GetWatchdogStatusAsync();
    Task<IEnumerable<MonitoredService>> GetMonitoredServicesAsync();
    Task<bool> RegisterServiceAsync(ServiceRegistration registration);
    Task<bool> DeregisterServiceAsync(string serviceId);
    Task<ServiceHealth> CheckServiceHealthAsync(string serviceId);
    Task<IEnumerable<ServiceHealth>> CheckAllServicesHealthAsync();
    Task<bool> ConfigureHealthCheckAsync(string serviceId, HealthCheckConfig config);
    Task<IEnumerable<WatchdogAlert>> GetActiveAlertsAsync();
    Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy);
    Task<bool> ResolveAlertAsync(string alertId, string resolution);
    Task<IEnumerable<WatchdogIncident>> GetIncidentHistoryAsync(DateTime from, DateTime to);
    Task<WatchdogMetrics> GetWatchdogMetricsAsync(DateTime from, DateTime to);
    Task<bool> TriggerManualHealthCheckAsync(string serviceId);
    Task<IEnumerable<RecoveryAction>> GetRecoveryActionsAsync(string serviceId);
    Task<bool> ExecuteRecoveryActionAsync(string serviceId, string actionId);
}

public record WatchdogStatus(
    string Status, int TotalServices, int HealthyServices,
    int DegradedServices, int UnhealthyServices,
    int ActiveAlerts, DateTime LastCheck, string Version);

public record MonitoredService(
    string ServiceId, string Name, string Endpoint,
    string Status, DateTime LastCheck, int ConsecutiveFailures,
    HealthCheckConfig Config, Dictionary<string, string> Metadata);

public record ServiceRegistration(
    string ServiceId, string Name, string Endpoint,
    HealthCheckConfig Config, Dictionary<string, string>? Metadata);

public record HealthCheckConfig(
    int IntervalSeconds, int TimeoutSeconds, int FailureThreshold,
    int SuccessThreshold, string[] HealthEndpoints,
    bool EnableAutoRecovery, string[] RecoveryActions);

public record ServiceHealth(
    string ServiceId, string Status, DateTime CheckedAt,
    int ResponseTimeMs, string? ErrorMessage,
    Dictionary<string, object> Details);

public record WatchdogAlert(
    string AlertId, string ServiceId, string Severity,
    string Title, string Description, DateTime CreatedAt,
    bool IsAcknowledged, string? AcknowledgedBy, DateTime? AcknowledgedAt);

public record WatchdogIncident(
    string IncidentId, string ServiceId, string Type,
    DateTime StartedAt, DateTime? ResolvedAt, TimeSpan Duration,
    string Resolution, IEnumerable<IncidentEvent> Events);

public record IncidentEvent(DateTime Timestamp, string Event, string Details);

public record WatchdogMetrics(
    DateTime FromDate, DateTime ToDate,
    int TotalHealthChecks, int SuccessfulChecks, int FailedChecks,
    double AverageResponseTimeMs, int TotalIncidents,
    TimeSpan TotalDowntime, Dictionary<string, ServiceMetrics> ServiceMetrics);

public record ServiceMetrics(
    string ServiceId, double Availability, double AverageResponseTimeMs,
    int HealthCheckCount, int FailureCount);

public record RecoveryAction(
    string ActionId, string Name, string Type,
    string Description, bool IsEnabled, int Priority);
