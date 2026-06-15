namespace KoreAudit.Module.Services;

public interface IKoreAuditService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Token Audit (Original)
    Task<AuditResult> AuditTokenAsync(string token, string complianceProfile, Dictionary<string, string>? meta);
    
    // Audit Trail Management
    Task<AuditEntryResult> CreateAuditEntryAsync(CreateAuditEntryRequest request);
    Task<AuditEntry> GetAuditEntryAsync(string auditId);
    Task<IEnumerable<AuditEntry>> QueryAuditTrailAsync(AuditQueryRequest query);
    Task<AuditTrailExport> ExportAuditTrailAsync(ExportRequest request);
    
    // Entity Auditing
    Task<EntityAuditResult> AuditEntityAsync(EntityAuditRequest request);
    Task<IEnumerable<EntityAuditEntry>> GetEntityAuditHistoryAsync(string entityId, DateTime? from = null, DateTime? to = null);
    Task<EntityComplianceStatus> GetEntityComplianceStatusAsync(string entityId);
    
    // Transaction Auditing
    Task<TransactionAuditResult> AuditTransactionAsync(TransactionAuditRequest request);
    Task<IEnumerable<TransactionAuditEntry>> GetTransactionAuditTrailAsync(string transactionId);
    Task<TransactionComplianceReport> GenerateTransactionComplianceReportAsync(string transactionId);
    
    // Compliance Auditing
    Task<ComplianceAuditResult> PerformComplianceAuditAsync(ComplianceAuditRequest request);
    Task<IEnumerable<ComplianceViolation>> GetComplianceViolationsAsync(ComplianceViolationQuery query);
    Task<bool> ResolveComplianceViolationAsync(string violationId, ResolutionRequest request);
    
    // Access Auditing
    Task<AccessAuditResult> LogAccessEventAsync(AccessEventRequest request);
    Task<IEnumerable<AccessAuditEntry>> GetAccessAuditLogAsync(AccessAuditQuery query);
    Task<AccessAnalytics> GetAccessAnalyticsAsync(string entityId, DateTime from, DateTime to);
    
    // Change Auditing
    Task<ChangeAuditResult> LogChangeEventAsync(ChangeEventRequest request);
    Task<IEnumerable<ChangeAuditEntry>> GetChangeHistoryAsync(string entityId, DateTime? from = null, DateTime? to = null);
    Task<ChangeComparison> CompareVersionsAsync(string entityId, string version1, string version2);
    
    // Reporting
    Task<AuditReport> GenerateAuditReportAsync(AuditReportRequest request);
    Task<ComplianceReport> GenerateComplianceReportAsync(ComplianceReportRequest request);
    Task<IEnumerable<AuditMetrics>> GetAuditMetricsAsync(MetricsRequest request);
    
    // Retention & Archival
    Task<ArchiveResult> ArchiveAuditRecordsAsync(ArchiveRequest request);
    Task<IEnumerable<ArchivedAuditRecord>> SearchArchivedRecordsAsync(ArchiveSearchRequest request);
    Task<bool> SetRetentionPolicyAsync(string entityType, RetentionPolicy policy);
}

// Original Types
public record AuditResult(string AuditId, string Status, string Signature);

// Audit Entry Types
public record CreateAuditEntryRequest(string EntityId, string EntityType, string Action, string ActorId, Dictionary<string, object> Data, string? CorrelationId = null);
public record AuditEntryResult(bool Success, string? AuditId, DateTime Timestamp, string? ErrorMessage);
public record AuditEntry(string AuditId, string EntityId, string EntityType, string Action, string ActorId, DateTime Timestamp, Dictionary<string, object> Data, string? CorrelationId, string Signature);
public record AuditQueryRequest(string? EntityId = null, string? EntityType = null, string? ActorId = null, string? Action = null, DateTime? From = null, DateTime? To = null, int Limit = 100, int Offset = 0);
public record ExportRequest(AuditQueryRequest Query, string Format = "json", bool IncludeSignatures = true);
public record AuditTrailExport(byte[] Content, string Format, int RecordCount, DateTime GeneratedAt);

// Entity Audit Types
public record EntityAuditRequest(string EntityId, string EntityType, string AuditType, Dictionary<string, object>? AuditData = null);
public record EntityAuditResult(bool Success, string? AuditId, string Status, IEnumerable<AuditFinding> Findings, string? ErrorMessage);
public record EntityAuditEntry(string AuditId, string EntityId, string AuditType, string Status, DateTime Timestamp, IEnumerable<AuditFinding> Findings);
public record AuditFinding(string Code, string Severity, string Description, string? Recommendation);
public record EntityComplianceStatus(string EntityId, bool IsCompliant, IEnumerable<string> ActiveViolations, DateTime LastAuditDate, DateTime NextAuditDue);

// Transaction Audit Types
public record TransactionAuditRequest(string TransactionId, string TransactionType, decimal Amount, string Currency, string SourceId, string DestinationId, Dictionary<string, object>? Metadata = null);
public record TransactionAuditResult(bool Success, string? AuditId, string Status, IEnumerable<string> Flags, string? ErrorMessage);
public record TransactionAuditEntry(string AuditId, string TransactionId, string Event, DateTime Timestamp, string ActorId, Dictionary<string, object> Data);
public record TransactionComplianceReport(string TransactionId, bool IsCompliant, IEnumerable<ComplianceCheck> Checks, DateTime GeneratedAt);
public record ComplianceCheck(string CheckType, bool Passed, string? Details);

// Compliance Audit Types
public record ComplianceAuditRequest(string EntityId, string ComplianceFramework, IEnumerable<string>? SpecificControls = null);
public record ComplianceAuditResult(bool Success, string? AuditId, int TotalControls, int PassedControls, int FailedControls, IEnumerable<ControlResult> Results);
public record ControlResult(string ControlId, string ControlName, bool Passed, string? Evidence, string? Recommendation);
public record ComplianceViolation(string ViolationId, string EntityId, string ControlId, string Description, string Severity, string Status, DateTime DetectedAt);
public record ComplianceViolationQuery(string? EntityId = null, string? Severity = null, string? Status = null, DateTime? From = null, DateTime? To = null, int Limit = 50);
public record ResolutionRequest(string ResolvedBy, string Resolution, string? Evidence = null);

// Access Audit Types
public record AccessEventRequest(string EntityId, string ResourceType, string AccessType, string ActorId, bool WasSuccessful, string? IpAddress = null, Dictionary<string, object>? Context = null);
public record AccessAuditResult(bool Success, string? AuditId, DateTime Timestamp);
public record AccessAuditEntry(string AuditId, string EntityId, string ResourceType, string AccessType, string ActorId, bool WasSuccessful, DateTime Timestamp, string? IpAddress);
public record AccessAuditQuery(string? EntityId = null, string? ActorId = null, string? AccessType = null, bool? WasSuccessful = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record AccessAnalytics(string EntityId, int TotalAccesses, int UniqueActors, int FailedAttempts, IEnumerable<AccessPattern> Patterns);
public record AccessPattern(string AccessType, int Count, IEnumerable<string> TopActors);

// Change Audit Types
public record ChangeEventRequest(string EntityId, string EntityType, string ChangeType, string ChangedBy, Dictionary<string, object> OldValues, Dictionary<string, object> NewValues);
public record ChangeAuditResult(bool Success, string? AuditId, string Version, DateTime Timestamp);
public record ChangeAuditEntry(string AuditId, string EntityId, string ChangeType, string ChangedBy, DateTime Timestamp, string Version, Dictionary<string, object> Changes);
public record ChangeComparison(string EntityId, string Version1, string Version2, IEnumerable<FieldChange> Changes);
public record FieldChange(string FieldName, object? OldValue, object? NewValue);

// Reporting Types
public record AuditReportRequest(string ReportType, DateTime From, DateTime To, string? EntityId = null, string Format = "pdf");
public record AuditReport(string ReportId, byte[] Content, string Format, DateTime GeneratedAt);
public record ComplianceReportRequest(string ComplianceFramework, DateTime AsOfDate, string? EntityId = null, string Format = "pdf");
public record ComplianceReport(string ReportId, byte[] Content, string Format, int TotalControls, int PassedControls, DateTime GeneratedAt);
public record MetricsRequest(DateTime From, DateTime To, string? EntityType = null, string Granularity = "daily");
public record AuditMetrics(DateTime Date, int TotalEvents, int ComplianceViolations, int AccessEvents, int ChangeEvents);

// Archival Types
public record ArchiveRequest(DateTime OlderThan, string? EntityType = null, bool DeleteAfterArchive = false);
public record ArchiveResult(bool Success, int RecordsArchived, string? ArchiveLocation, string? ErrorMessage);
public record ArchivedAuditRecord(string AuditId, string EntityId, string EntityType, DateTime OriginalTimestamp, DateTime ArchivedAt, string ArchiveLocation);
public record ArchiveSearchRequest(string? EntityId = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record RetentionPolicy(int RetentionDays, bool AutoArchive, int ArchiveAfterDays, bool AutoDelete, int DeleteAfterDays);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, long TotalAuditRecords, int OpenViolations);
