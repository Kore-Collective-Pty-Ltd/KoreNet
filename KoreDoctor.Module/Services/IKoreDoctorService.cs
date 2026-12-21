namespace KoreDoctor.Module.Services;

public interface IKoreDoctorService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Diagnostics
    Task<DiagnosticReport> RunDiagnosticsAsync(DiagnosticRequest request);
    Task<DiagnosticReport> GetDiagnosticReportAsync(string reportId);
    Task<IEnumerable<DiagnosticReport>> GetDiagnosticHistoryAsync(DiagnosticQuery query);
    Task<SystemHealth> GetSystemHealthAsync();
    Task<IEnumerable<ComponentHealth>> GetComponentHealthAsync();
    
    // Service Checks
    Task<ServiceCheckResult> CheckServiceAsync(string serviceId);
    Task<IEnumerable<ServiceCheckResult>> CheckAllServicesAsync();
    Task<bool> ConfigureServiceCheckAsync(string serviceId, ServiceCheckConfig config);
    Task<ServiceCheckConfig> GetServiceCheckConfigAsync(string serviceId);
    
    // Connectivity Tests
    Task<ConnectivityResult> TestConnectivityAsync(ConnectivityRequest request);
    Task<IEnumerable<ConnectivityResult>> TestAllEndpointsAsync();
    Task<DatabaseConnectivity> TestDatabaseConnectivityAsync(string connectionId);
    Task<ExternalServiceConnectivity> TestExternalServiceAsync(string serviceId);
    
    // Performance Analysis
    Task<PerformanceReport> AnalyzePerformanceAsync(PerformanceRequest request);
    Task<IEnumerable<PerformanceMetric>> GetPerformanceMetricsAsync(string componentId, DateTime from, DateTime to);
    Task<ResourceUtilization> GetResourceUtilizationAsync();
    Task<IEnumerable<Bottleneck>> IdentifyBottlenecksAsync();
    
    // Log Analysis
    Task<LogAnalysisResult> AnalyzeLogsAsync(LogAnalysisRequest request);
    Task<IEnumerable<LogPattern>> GetLogPatternsAsync(DateTime from, DateTime to);
    Task<IEnumerable<ErrorSummary>> GetErrorSummaryAsync(DateTime from, DateTime to);
    Task<IEnumerable<AnomalyDetection>> DetectAnomaliesAsync(AnomalyRequest request);
    
    // Remediation
    Task<RemediationPlan> GenerateRemediationPlanAsync(string issueId);
    Task<RemediationResult> ExecuteRemediationAsync(string planId);
    Task<IEnumerable<RemediationHistory>> GetRemediationHistoryAsync(RemediationQuery query);
    Task<bool> RollbackRemediationAsync(string remediationId);
    
    // Alerts & Notifications
    Task<IEnumerable<HealthAlert>> GetActiveAlertsAsync();
    Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy);
    Task<bool> ConfigureAlertAsync(AlertConfig config);
    Task<IEnumerable<AlertConfig>> GetAlertConfigsAsync();
}

// Diagnostic Types
public record DiagnosticRequest(IEnumerable<string>? Components = null, DiagnosticLevel Level = DiagnosticLevel.Standard, bool IncludePerformance = true);
public record DiagnosticReport(string ReportId, DateTime GeneratedAt, DiagnosticLevel Level, OverallStatus Status, IEnumerable<ComponentDiagnostic> Components, IEnumerable<Issue> Issues);
public record DiagnosticQuery(DateTime? From = null, DateTime? To = null, OverallStatus? Status = null, int Limit = 100);
public record ComponentDiagnostic(string ComponentId, string ComponentName, OverallStatus Status, IEnumerable<CheckResult> Checks, TimeSpan Duration);
public record CheckResult(string CheckName, bool Passed, string? Message, Dictionary<string, object>? Details = null);
public enum DiagnosticLevel { Quick, Standard, Deep, Full }
public enum OverallStatus { Healthy, Degraded, Unhealthy, Critical }

// System Health Types
public record SystemHealth(OverallStatus Status, decimal HealthScore, int TotalComponents, int HealthyComponents, int DegradedComponents, int UnhealthyComponents, DateTime LastUpdated);
public record ComponentHealth(string ComponentId, string ComponentName, OverallStatus Status, decimal HealthScore, DateTime LastChecked, string? Message);

// Service Check Types
public record ServiceCheckResult(string ServiceId, string ServiceName, bool IsHealthy, TimeSpan ResponseTime, DateTime CheckedAt, string? ErrorMessage);
public record ServiceCheckConfig(string ServiceId, TimeSpan Interval, TimeSpan Timeout, int RetryCount, bool AlertOnFailure);

// Connectivity Types
public record ConnectivityRequest(string Endpoint, ConnectivityType Type, TimeSpan? Timeout = null);
public record ConnectivityResult(string Endpoint, ConnectivityType Type, bool IsReachable, TimeSpan Latency, DateTime TestedAt, string? ErrorMessage);
public record DatabaseConnectivity(string ConnectionId, string DatabaseType, bool IsConnected, TimeSpan Latency, int ActiveConnections, int MaxConnections);
public record ExternalServiceConnectivity(string ServiceId, string ServiceName, bool IsReachable, TimeSpan Latency, string? Version, DateTime TestedAt);
public enum ConnectivityType { HTTP, HTTPS, TCP, UDP, gRPC, Database }

// Performance Types
public record PerformanceRequest(string? ComponentId = null, DateTime? From = null, DateTime? To = null, IEnumerable<string>? Metrics = null);
public record PerformanceReport(string ReportId, DateTime GeneratedAt, IEnumerable<PerformanceMetric> Metrics, IEnumerable<PerformanceIssue> Issues, IEnumerable<Recommendation> Recommendations);
public record PerformanceMetric(string MetricName, string ComponentId, decimal Value, string Unit, decimal? Threshold, bool IsWithinThreshold);
public record PerformanceIssue(string IssueId, string ComponentId, string Description, string Severity, decimal Impact);
public record Recommendation(string RecommendationId, string Category, string Description, string Priority, decimal ExpectedImprovement);
public record ResourceUtilization(decimal CpuPercent, decimal MemoryPercent, decimal DiskPercent, decimal NetworkPercent, DateTime Timestamp);
public record Bottleneck(string ComponentId, string Type, string Description, decimal Impact, IEnumerable<string> AffectedServices);

// Log Analysis Types
public record LogAnalysisRequest(DateTime From, DateTime To, IEnumerable<string>? LogLevels = null, IEnumerable<string>? Components = null);
public record LogAnalysisResult(string AnalysisId, DateTime From, DateTime To, int TotalLogs, int ErrorCount, int WarningCount, IEnumerable<LogPattern> Patterns, IEnumerable<ErrorSummary> Errors);
public record LogPattern(string PatternId, string Pattern, int Occurrences, string Severity, DateTime FirstSeen, DateTime LastSeen);
public record ErrorSummary(string ErrorType, string Message, int Occurrences, IEnumerable<string> AffectedComponents, DateTime FirstOccurrence, DateTime LastOccurrence);
public record AnomalyRequest(DateTime From, DateTime To, decimal SensitivityThreshold = 0.95m);
public record AnomalyDetection(string AnomalyId, string Type, string Description, decimal Confidence, DateTime DetectedAt, Dictionary<string, object>? Context = null);

// Remediation Types
public record RemediationPlan(string PlanId, string IssueId, string Description, IEnumerable<RemediationStep> Steps, decimal EstimatedImpact, TimeSpan EstimatedDuration);
public record RemediationStep(int Order, string Action, string Description, bool RequiresApproval, TimeSpan EstimatedDuration);
public record RemediationResult(string RemediationId, string PlanId, bool Success, DateTime ExecutedAt, TimeSpan Duration, string? ErrorMessage);
public record RemediationHistory(string RemediationId, string IssueId, string Description, bool Success, DateTime ExecutedAt, string ExecutedBy);
public record RemediationQuery(DateTime? From = null, DateTime? To = null, bool? Success = null, int Limit = 100);

// Alert Types
public record HealthAlert(string AlertId, string ComponentId, string Type, string Severity, string Message, DateTime CreatedAt, bool IsAcknowledged, string? AcknowledgedBy);
public record AlertConfig(string AlertId, string ComponentId, string MetricName, string Condition, decimal Threshold, string Severity, bool IsEnabled);
public record Issue(string IssueId, string ComponentId, string Type, string Description, string Severity, DateTime DetectedAt);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int MonitoredComponents, int ActiveIssues);
