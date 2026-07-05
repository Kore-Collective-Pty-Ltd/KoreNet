namespace One.KoreNet.Module.Services;

public interface IUnifiedDashboardService
{
    Task<DashboardOverview> GetDashboardOverviewAsync();
    Task<IEnumerable<ModuleStatus>> GetAllModuleStatusesAsync();
    Task<IEnumerable<TransactionSummary>> GetRecentTransactionsAsync(int count);
    Task<SystemMetrics> GetSystemMetricsAsync();
    Task<IEnumerable<AlertNotification>> GetActiveAlertsAsync();
    Task<bool> AcknowledgeAlertAsync(string alertId);
    Task<VaultOverview> GetVaultOverviewAsync();
    Task<ComplianceOverview> GetComplianceOverviewAsync();
    Task<BlockchainOverview> GetBlockchainOverviewAsync();
    Task<IEnumerable<AuditLogEntry>> GetAuditLogAsync(DateTime from, DateTime to, int limit);
    Task<UserActivitySummary> GetUserActivitySummaryAsync(string userId);
    Task<IEnumerable<ScheduledTask>> GetScheduledTasksAsync();
    Task<bool> TriggerManualTaskAsync(string taskId);
    Task<ReportGenerationResult> GenerateReportAsync(ReportRequest request);
    Task<IEnumerable<IntegrationStatus>> GetIntegrationStatusesAsync();
}

public record DashboardOverview(
    int TotalModules, int HealthyModules, int DegradedModules,
    decimal TotalTransactionVolume, int TransactionsToday,
    int ActiveUsers, int PendingApprovals,
    DateTime LastUpdated, string SystemStatus);

public record ModuleStatus(
    string ModuleName, string Status, string Version,
    DateTime LastHealthCheck, int RequestsPerMinute,
    double AverageLatencyMs, Dictionary<string, string> Metadata);

public record TransactionSummary(
    string TransactionId, string KoreId, string Type,
    decimal Amount, string Currency, string Status,
    DateTime Timestamp, string OriginatorName, string BeneficiaryName);

public record SystemMetrics(
    double CpuUsage, double MemoryUsage, double DiskUsage,
    long ActiveConnections, long RequestsPerSecond,
    double AverageResponseTimeMs, Dictionary<string, double> ServiceLatencies);

public record AlertNotification(
    string AlertId, string Severity, string Title,
    string Description, string Source, DateTime Timestamp,
    bool IsAcknowledged, string? AcknowledgedBy);

public record VaultOverview(
    int TotalVaults, int ActiveVaults, decimal TotalBalance,
    Dictionary<string, decimal> BalanceByCurrency,
    int PendingWithdrawals, int PendingDeposits);

public record ComplianceOverview(
    int TotalScreenings, int PendingReviews, int FlaggedTransactions,
    double ComplianceRate, DateTime LastAuditDate,
    Dictionary<string, int> ScreeningsByType);

public record BlockchainOverview(
    int SupportedChains, int ActiveValidators,
    long TotalTransactionsAnchored, DateTime LastAnchorTime,
    Dictionary<string, string> ChainStatuses);

public record AuditLogEntry(
    string EntryId, DateTime Timestamp, string UserId,
    string Action, string Resource, string Details,
    string IpAddress, bool Success);

public record UserActivitySummary(
    string UserId, int TotalActions, int TransactionsInitiated,
    int ApprovalsGiven, DateTime LastLogin, DateTime LastAction,
    Dictionary<string, int> ActionsByType);

public record ScheduledTask(
    string TaskId, string Name, string Schedule,
    DateTime? LastRun, DateTime? NextRun, string Status,
    int SuccessCount, int FailureCount);

public record ReportRequest(
    string ReportType, DateTime FromDate, DateTime ToDate,
    string Format, Dictionary<string, string> Parameters);

public record ReportGenerationResult(
    bool Success, string? ReportId, string? DownloadUrl,
    string? ErrorMessage, DateTime GeneratedAt);

public record IntegrationStatus(
    string IntegrationName, string Type, string Status,
    DateTime LastSync, int PendingItems, string? ErrorMessage);
