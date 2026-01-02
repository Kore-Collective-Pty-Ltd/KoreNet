namespace KoreOrchestrator.Module.Models;

/// <summary>
/// </summary>
public class OrchestratorDashboardData
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public SystemHealthMetrics SystemHealth { get; set; } = new();
    public List<ModuleStatusData> ModuleStatuses { get; set; } = new();
    public List<TransactionMetrics> RecentTransactions { get; set; } = new();
    public PerformanceMetrics Performance { get; set; } = new();
    public AlertsSummary Alerts { get; set; } = new();
}

public class SystemHealthMetrics
{
    public string OverallStatus { get; set; } = "HEALTHY";
    public double CpuUsagePercent { get; set; }
    public double MemoryUsagePercent { get; set; }
    public int ActiveConnections { get; set; }
    public int TotalModules { get; set; }
    public int HealthyModules { get; set; }
    public int DegradedModules { get; set; }
    public int FailedModules { get; set; }
    public Dictionary<string, string> ServiceEndpoints { get; set; } = new();
}

public class ModuleStatusData
{
    public string ModuleName { get; set; } = string.Empty;
    public string Status { get; set; } = "OPERATIONAL";
    public DateTime LastHealthCheck { get; set; } = DateTime.UtcNow;
    public int RequestsProcessed { get; set; }
    public int ErrorCount { get; set; }
    public double AverageResponseTimeMs { get; set; }
    public string Version { get; set; } = "7.7.7";
    public Dictionary<string, object> Metrics { get; set; } = new();
}

public class TransactionMetrics
{
    public string TransactionId { get; set; } = string.Empty;
    public string TransactionType { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Status { get; set; } = "COMPLETED";
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public int ProcessingTimeMs { get; set; }
    public List<string> ModulesInvolved { get; set; } = new();
}

public class PerformanceMetrics
{
    public int TotalTransactions24h { get; set; }
    public int SuccessfulTransactions { get; set; }
    public int FailedTransactions { get; set; }
    public double SuccessRate { get; set; }
    public double AverageProcessingTimeMs { get; set; }
    public double ThroughputPerSecond { get; set; }
    public Dictionary<string, int> TransactionsByType { get; set; } = new();
}

public class AlertsSummary
{
    public int CriticalAlerts { get; set; }
    public int WarningAlerts { get; set; }
    public int InfoAlerts { get; set; }
    public List<AlertDetail> RecentAlerts { get; set; } = new();
}

public class AlertDetail
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string Severity { get; set; } = "INFO";
    public string Message { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public bool Acknowledged { get; set; }
}

/// <summary>
/// </summary>
public class ModuleDashboardData
{
    public string ModuleName { get; set; } = string.Empty;
    public string ModuleVersion { get; set; } = "7.7.7";
    public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    public ModuleHealthStatus Health { get; set; } = new();
    public List<ModuleOperation> RecentOperations { get; set; } = new();
    public Dictionary<string, object> CustomMetrics { get; set; } = new();
}

public class ModuleHealthStatus
{
    public string Status { get; set; } = "HEALTHY";
    public bool IsOperational { get; set; } = true;
    public DateTime LastHealthCheck { get; set; } = DateTime.UtcNow;
    public List<string> Dependencies { get; set; } = new();
    public Dictionary<string, bool> DependencyStatus { get; set; } = new();
}

public class ModuleOperation
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string OperationType { get; set; } = string.Empty;
    public DateTime StartTime { get; set; } = DateTime.UtcNow;
    public DateTime? EndTime { get; set; }
    public string Status { get; set; } = "IN_PROGRESS";
    public Dictionary<string, object> Parameters { get; set; } = new();
    public Dictionary<string, object> Results { get; set; } = new();
}

/// <summary>
/// </summary>
public class OrchestratorReport
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string ReportType { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public DateTime PeriodStart { get; set; }
    public DateTime PeriodEnd { get; set; }
    public ReportSummary Summary { get; set; } = new();
    public List<ReportSection> Sections { get; set; } = new();
    public Dictionary<string, object> RawData { get; set; } = new();
}

public class ReportSummary
{
    public int TotalTransactions { get; set; }
    public decimal TotalVolume { get; set; }
    public int SuccessfulOperations { get; set; }
    public int FailedOperations { get; set; }
    public double SuccessRate { get; set; }
    public List<string> KeyFindings { get; set; } = new();
}

public class ReportSection
{
    public string SectionName { get; set; } = string.Empty;
    public string SectionType { get; set; } = string.Empty;
    public Dictionary<string, object> Data { get; set; } = new();
    public List<ReportChart> Charts { get; set; } = new();
}

public class ReportChart
{
    public string ChartType { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public List<ChartDataPoint> DataPoints { get; set; } = new();
}

public class ChartDataPoint
{
    public string Label { get; set; } = string.Empty;
    public double Value { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}
