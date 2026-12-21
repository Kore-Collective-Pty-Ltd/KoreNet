namespace KorePulse.Module.Services;

public interface IKorePulseService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Heartbeat & Monitoring
    Task<bool> SendHeartbeatAsync(HeartbeatRequest request);
    Task<HeartbeatStatus> GetHeartbeatStatusAsync(string serviceId);
    Task<IEnumerable<HeartbeatStatus>> GetAllHeartbeatsAsync();
    Task<bool> ConfigureHeartbeatAsync(string serviceId, HeartbeatConfig config);
    
    // Service Health
    Task<ServiceHealth> GetServiceHealthAsync(string serviceId);
    Task<IEnumerable<ServiceHealth>> GetAllServiceHealthAsync();
    Task<bool> ReportServiceHealthAsync(ServiceHealthReport report);
    Task<HealthTrend> GetHealthTrendAsync(string serviceId, DateTime from, DateTime to);
    
    // Metrics Collection
    Task<bool> RecordMetricAsync(MetricRecord record);
    Task<IEnumerable<MetricRecord>> GetMetricsAsync(MetricQuery query);
    Task<MetricAggregation> GetMetricAggregationAsync(string metricName, DateTime from, DateTime to, AggregationType aggregation);
    Task<bool> ConfigureMetricAsync(string metricName, MetricConfig config);
    
    // Alerting
    Task<Alert> CreateAlertAsync(CreateAlertRequest request);
    Task<Alert> GetAlertAsync(string alertId);
    Task<IEnumerable<Alert>> GetActiveAlertsAsync(string? serviceId = null);
    Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy);
    Task<bool> ResolveAlertAsync(string alertId, string resolvedBy, string resolution);
    Task<bool> ConfigureAlertRuleAsync(AlertRule rule);
    Task<IEnumerable<AlertRule>> GetAlertRulesAsync(string? serviceId = null);
    
    // Dashboard & Visualization
    Task<Dashboard> GetDashboardAsync(string dashboardId);
    Task<IEnumerable<Dashboard>> ListDashboardsAsync();
    Task<Dashboard> CreateDashboardAsync(CreateDashboardRequest request);
    Task<bool> UpdateDashboardAsync(string dashboardId, DashboardUpdate update);
    Task<bool> DeleteDashboardAsync(string dashboardId);
    
    // System Status
    Task<SystemStatus> GetSystemStatusAsync();
    Task<IEnumerable<ComponentStatus>> GetComponentStatusesAsync();
    Task<bool> SetMaintenanceModeAsync(string componentId, bool enabled, string reason);
    Task<IEnumerable<MaintenanceWindow>> GetMaintenanceWindowsAsync();

    // UETR Search — compulsory across all Kore services
    Task<PulseUetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);
}

public record PulseUetrSearchResult(
    bool Success,
    string Uetr,
    string? KoreId,
    string? CoreStatus,
    string? KoreStatus,
    decimal? Amount,
    string? Currency,
    string? BeneficiaryName,
    string? BeneficiaryAccount,
    string? SenderBic,
    string? BeneficiaryBic,
    string Source,
    DateTime Timestamp,
    Dictionary<string, object> AdditionalData
);

// Heartbeat Types
public record HeartbeatRequest(string ServiceId, string ServiceName, Dictionary<string, object>? Metadata = null);
public record HeartbeatStatus(string ServiceId, string ServiceName, DateTime LastHeartbeat, TimeSpan Interval, bool IsHealthy, int MissedHeartbeats);
public record HeartbeatConfig(TimeSpan Interval, int MissedThreshold, bool AlertOnMissed);

// Service Health Types
public record ServiceHealth(string ServiceId, string ServiceName, HealthState State, decimal HealthScore, IEnumerable<HealthCheck> Checks, DateTime LastUpdated);
public record ServiceHealthReport(string ServiceId, HealthState State, IEnumerable<HealthCheck> Checks, Dictionary<string, object>? Metadata = null);
public record HealthCheck(string CheckName, bool Passed, string? Message, TimeSpan? Duration);
public record HealthTrend(string ServiceId, IEnumerable<HealthDataPoint> DataPoints, decimal AverageHealth, DateTime From, DateTime To);
public record HealthDataPoint(DateTime Timestamp, decimal HealthScore, HealthState State);
public enum HealthState { Healthy, Degraded, Unhealthy, Unknown }

// Metric Types
public record MetricRecord(string MetricName, decimal Value, DateTime Timestamp, Dictionary<string, string>? Tags = null);
public record MetricQuery(string MetricName, DateTime From, DateTime To, Dictionary<string, string>? Tags = null, int Limit = 1000);
public record MetricAggregation(string MetricName, decimal Value, AggregationType Aggregation, int DataPoints, DateTime From, DateTime To);
public record MetricConfig(string MetricName, string Unit, decimal? MinValue, decimal? MaxValue, TimeSpan RetentionPeriod);
public enum AggregationType { Sum, Average, Min, Max, Count, Percentile95, Percentile99 }

// Alert Types
public record CreateAlertRequest(string ServiceId, string Title, string Description, AlertSeverity Severity, Dictionary<string, object>? Context = null);
public record Alert(string AlertId, string ServiceId, string Title, string Description, AlertSeverity Severity, AlertState State, DateTime CreatedAt, string? AcknowledgedBy, DateTime? AcknowledgedAt, string? ResolvedBy, DateTime? ResolvedAt);
public record AlertRule(string RuleId, string ServiceId, string MetricName, string Condition, decimal Threshold, AlertSeverity Severity, bool IsEnabled);
public enum AlertSeverity { Info, Warning, Error, Critical }
public enum AlertState { Active, Acknowledged, Resolved }

// Dashboard Types
public record Dashboard(string DashboardId, string Name, string Description, IEnumerable<DashboardWidget> Widgets, DateTime CreatedAt, DateTime LastModified);
public record CreateDashboardRequest(string Name, string Description, IEnumerable<DashboardWidget> Widgets);
public record DashboardUpdate(string? Name = null, string? Description = null, IEnumerable<DashboardWidget>? Widgets = null);
public record DashboardWidget(string WidgetId, string Type, string Title, WidgetConfig Config, int Row, int Column, int Width, int Height);
public record WidgetConfig(string MetricName, string? ServiceId, ChartType ChartType, TimeSpan TimeRange);
public enum ChartType { Line, Bar, Gauge, Table, Heatmap }

// System Status Types
public record SystemStatus(HealthState OverallState, int TotalServices, int HealthyServices, int DegradedServices, int UnhealthyServices, DateTime LastUpdated);
public record ComponentStatus(string ComponentId, string ComponentName, HealthState State, string? Message, DateTime LastUpdated);
public record MaintenanceWindow(string WindowId, string ComponentId, DateTime StartTime, DateTime EndTime, string Reason, string CreatedBy);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int MonitoredServices, int ActiveAlerts);
