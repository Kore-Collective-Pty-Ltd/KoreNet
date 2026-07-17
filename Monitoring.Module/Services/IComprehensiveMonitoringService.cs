namespace Monitoring.Module.Services;

public interface IComprehensiveMonitoringService
{
    Task<ClusterHealthReport> GetClusterHealthAsync();
    Task<IEnumerable<NodeMetrics>> GetNodeMetricsAsync();
    Task<IEnumerable<ServiceHealthCheck>> PerformHealthChecksAsync();
    Task<IEnumerable<MetricTimeSeries>> GetMetricTimeSeriesAsync(string metricName, DateTime from, DateTime to);
    Task<bool> ConfigureAlertRuleAsync(AlertRule rule);
    Task<IEnumerable<AlertRule>> GetAlertRulesAsync();
    Task<bool> DeleteAlertRuleAsync(string ruleId);
    Task<IEnumerable<IncidentReport>> GetActiveIncidentsAsync();
    Task<bool> CreateIncidentAsync(IncidentCreationRequest request);
    Task<bool> ResolveIncidentAsync(string incidentId, string resolution);
    Task<PerformanceReport> GeneratePerformanceReportAsync(DateTime from, DateTime to);
    Task<IEnumerable<LogEntry>> QueryLogsAsync(LogQuery query);
    Task<ResourceUtilization> GetResourceUtilizationAsync();
    Task<IEnumerable<DependencyHealth>> GetDependencyHealthAsync();
    Task<SLAReport> GetSLAReportAsync(DateTime from, DateTime to);
}

public record ClusterHealthReport(
    string Status, int TotalNodes, int HealthyNodes,
    int TotalPods, int RunningPods, int PendingPods,
    double CpuUtilization, double MemoryUtilization,
    DateTime LastCheck, Dictionary<string, string> NamespaceStatuses);

public record NodeMetrics(
    string NodeName, string Status, double CpuUsage,
    double MemoryUsage, double DiskUsage, int PodCount,
    long NetworkBytesIn, long NetworkBytesOut, DateTime Timestamp);

public record ServiceHealthCheck(
    string ServiceName, string Endpoint, string Status,
    int ResponseTimeMs, int StatusCode, string? ErrorMessage,
    DateTime CheckTime, Dictionary<string, string> Metadata);

public record MetricTimeSeries(
    string MetricName, DateTime Timestamp, double Value,
    Dictionary<string, string> Labels);

public record AlertRule(
    string RuleId, string Name, string MetricName,
    string Condition, double Threshold, string Severity,
    string[] NotificationChannels, bool IsEnabled, TimeSpan EvaluationInterval);

public record IncidentReport(
    string IncidentId, string Title, string Severity,
    string Status, string Description, string AffectedService,
    DateTime CreatedAt, DateTime? ResolvedAt, string? AssignedTo,
    List<IncidentUpdate> Updates);

public record IncidentUpdate(DateTime Timestamp, string Author, string Message);

public record IncidentCreationRequest(
    string Title, string Severity, string Description,
    string AffectedService, string? AssignTo);

public record PerformanceReport(
    DateTime FromDate, DateTime ToDate,
    double AverageResponseTime, double P95ResponseTime,
    double P99ResponseTime, long TotalRequests,
    double ErrorRate, double Availability,
    Dictionary<string, ServicePerformance> ServiceBreakdown);

public record ServicePerformance(
    string ServiceName, double AverageLatency,
    long RequestCount, double ErrorRate, double Availability);

public record LogQuery(
    DateTime From, DateTime To, string? ServiceName,
    string? Level, string? SearchText, int Limit);

public record LogEntry(
    DateTime Timestamp, string Level, string ServiceName,
    string Message, string? TraceId, string? SpanId,
    Dictionary<string, string> Attributes);

public record ResourceUtilization(
    double TotalCpuCores, double UsedCpuCores,
    long TotalMemoryBytes, long UsedMemoryBytes,
    long TotalDiskBytes, long UsedDiskBytes,
    Dictionary<string, ResourceUsage> ByNamespace);

public record ResourceUsage(
    string Namespace, double CpuUsage, long MemoryUsage,
    int PodCount, int ServiceCount);

public record DependencyHealth(
    string DependencyName, string Type, string Status,
    int LatencyMs, DateTime LastCheck, string? ErrorMessage);

public record SLAReport(
    DateTime FromDate, DateTime ToDate,
    double TargetAvailability, double ActualAvailability,
    double TargetResponseTime, double ActualResponseTime,
    int TotalIncidents, TimeSpan TotalDowntime,
    Dictionary<string, SLAMetric> MetricBreakdown);

public record SLAMetric(string MetricName, double Target, double Actual, bool Met);
