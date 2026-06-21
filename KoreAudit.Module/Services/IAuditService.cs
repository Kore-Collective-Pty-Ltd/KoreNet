namespace KoreAudit.Module.Services;

public interface IAuditService
{
    Task<bool> LogAuditEventAsync(AuditEvent auditEvent);
    Task<IEnumerable<AuditEvent>> GetAuditEventsAsync(AuditQuery query);
    Task<AuditTrail> GetAuditTrailAsync(string entityId, string entityType);
    Task<ComplianceAuditReport> GenerateComplianceReportAsync(DateTime from, DateTime to);
    Task<IEnumerable<AuditSummary>> GetAuditSummaryAsync(DateTime from, DateTime to);
    Task<bool> ArchiveAuditEventsAsync(DateTime before);
    Task<IEnumerable<AuditPolicy>> GetAuditPoliciesAsync();
    Task<bool> UpdateAuditPolicyAsync(AuditPolicy policy);
    Task<DataAccessReport> GetDataAccessReportAsync(string userId, DateTime from, DateTime to);
    Task<IEnumerable<SecurityEvent>> GetSecurityEventsAsync(DateTime from, DateTime to);
    Task<bool> ExportAuditLogsAsync(AuditExportRequest request);
    Task<AuditStatistics> GetAuditStatisticsAsync(DateTime from, DateTime to);
    Task<IEnumerable<AnomalyDetection>> DetectAnomaliesAsync(DateTime from, DateTime to);
    Task<RetentionReport> GetRetentionReportAsync();
}

public record AuditEvent(
    string EventId, DateTime Timestamp, string UserId,
    string Action, string EntityType, string EntityId,
    string Description, string IpAddress, string UserAgent,
    Dictionary<string, object>? OldValues, Dictionary<string, object>? NewValues,
    string Severity, bool Success, string? ErrorMessage);

public record AuditQuery(
    DateTime? From, DateTime? To, string? UserId,
    string? EntityType, string? Action, string? Severity,
    int Skip, int Take);

public record AuditTrail(
    string EntityId, string EntityType,
    IEnumerable<AuditEvent> Events, DateTime FirstEvent,
    DateTime LastEvent, int TotalChanges);

public record ComplianceAuditReport(
    DateTime FromDate, DateTime ToDate,
    int TotalEvents, int SecurityEvents, int DataAccessEvents,
    int ConfigurationChanges, int FailedAttempts,
    IEnumerable<AuditComplianceViolation> Violations,
    Dictionary<string, int> EventsByCategory);

public record AuditComplianceViolation(
    string ViolationId, DateTime Timestamp, string Type,
    string Description, string Severity, string UserId,
    string RecommendedAction);

public record AuditSummary(
    string Category, int EventCount, int UniqueUsers,
    int SuccessCount, int FailureCount, DateTime LastEvent);

public record AuditPolicy(
    string PolicyId, string Name, string EntityType,
    string[] AuditedActions, int RetentionDays,
    bool IsEnabled, bool AlertOnFailure);

public record DataAccessReport(
    string UserId, DateTime FromDate, DateTime ToDate,
    int TotalAccesses, IEnumerable<DataAccessEntry> Accesses,
    Dictionary<string, int> AccessByEntityType);

public record DataAccessEntry(
    DateTime Timestamp, string EntityType, string EntityId,
    string Action, string IpAddress);

public record SecurityEvent(
    string EventId, DateTime Timestamp, string Type,
    string Description, string UserId, string IpAddress,
    string Severity, bool RequiresAction);

public record AuditExportRequest(
    DateTime From, DateTime To, string Format,
    string[] EntityTypes, string? UserId);

public record AuditStatistics(
    DateTime FromDate, DateTime ToDate,
    long TotalEvents, Dictionary<string, long> EventsByAction,
    Dictionary<string, long> EventsByUser,
    Dictionary<string, long> EventsBySeverity,
    double AverageEventsPerDay);

public record AnomalyDetection(
    string AnomalyId, DateTime DetectedAt, string Type,
    string Description, double ConfidenceScore,
    string[] AffectedEntities, string RecommendedAction);

public record RetentionReport(
    long TotalEvents, long ArchivedEvents,
    DateTime OldestEvent, DateTime NewestEvent,
    Dictionary<string, long> EventsByMonth,
    long StorageUsedBytes);
