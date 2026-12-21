namespace KoreCompliance.Module.Services;

public interface IKoreComplianceService
{
    Task<AmlScreeningResultDto> ScreenAmlAsync(AmlScreeningRequestDto request, CancellationToken ct = default);
    Task<PepCheckResultDto> CheckPepAsync(PepCheckRequestDto request, CancellationToken ct = default);
    Task<SanctionsCheckResultDto> CheckSanctionsAsync(SanctionsCheckRequestDto request, CancellationToken ct = default);
    Task<TransactionMonitoringResultDto> MonitorTransactionAsync(TransactionMonitoringRequestDto request, CancellationToken ct = default);
    Task<FileSarResultDto> FileSarAsync(FileSarRequestDto request, CancellationToken ct = default);
    Task<FileCtrResultDto> FileCtrAsync(FileCtrRequestDto request, CancellationToken ct = default);
    Task<RiskRatingResultDto> CalculateRiskRatingAsync(RiskRatingRequestDto request, CancellationToken ct = default);
    Task<ComplianceAlertDto> CreateAlertAsync(CreateAlertRequestDto request, CancellationToken ct = default);
    Task<ResolveAlertResultDto> ResolveAlertAsync(ResolveAlertRequestDto request, CancellationToken ct = default);
    Task<IReadOnlyList<ComplianceAlertDto>> GetOpenAlertsAsync(string? entityId = null, string? alertType = null, string? correlationId = null, CancellationToken ct = default);
    Task<ComplianceCaseDto> CreateCaseAsync(CreateCaseRequestDto request, CancellationToken ct = default);
    Task<ComplianceCaseDto> GetCaseAsync(string caseId, string correlationId, CancellationToken ct = default);
    Task<WatchlistMatchDto> CheckWatchlistAsync(WatchlistCheckRequestDto request, CancellationToken ct = default);
    Task<ComplianceReportDto> GenerateComplianceReportAsync(ComplianceReportRequestDto request, CancellationToken ct = default);
    Task<ComplianceHealthDto> GetComplianceHealthAsync(string correlationId, CancellationToken ct = default);
}

public record AmlScreeningRequestDto(string EntityId, string EntityType, string FullName, string? DateOfBirth, string? Nationality, string? IdNumber, string CorrelationId);
public record AmlScreeningResultDto(bool Success, string EntityId, string ScreeningId, string RiskLevel, IReadOnlyList<AmlMatchDto> Matches, bool RequiresReview, DateTime ScreenedAt);
public record AmlMatchDto(string Source, string MatchedName, decimal MatchScore, string Category, string? MatchedId);
public record PepCheckRequestDto(string EntityId, string FullName, string? Country, string? DateOfBirth, string CorrelationId);
public record PepCheckResultDto(bool Success, string EntityId, bool IsPep, string? PepCategory, IReadOnlyList<string> Positions, decimal MatchScore, DateTime CheckedAt);
public record SanctionsCheckRequestDto(string EntityId, string EntityName, string? Country, string? PassportNumber, string? IdNumber, string CorrelationId);
public record SanctionsCheckResultDto(bool Success, string EntityId, bool IsSanctioned, IReadOnlyList<SanctionsMatchDto> Matches, DateTime CheckedAt);
public record SanctionsMatchDto(string List, string Program, string MatchedName, decimal MatchScore, string? MatchedId);
public record TransactionMonitoringRequestDto(string TransactionId, string AccountId, decimal Amount, string Currency, string TransactionType, string? CounterpartyId, IDictionary<string, string> Metadata, string CorrelationId);
public record TransactionMonitoringResultDto(bool Success, string TransactionId, string Decision, IReadOnlyList<string> TriggeredRules, string RiskScore, bool FlaggedForReview, string? AlertId, DateTime MonitoredAt);
public record FileSarRequestDto(string CaseId, string SubjectEntityId, string SubjectName, string SuspiciousActivityType, string Description, decimal? AmountInvolved, string Currency, DateTime ActivityDateFrom, DateTime ActivityDateTo, string FilingOfficerId, string CorrelationId);
public record FileSarResultDto(bool Success, string SarId, string CaseId, string FilingStatus, DateTime FiledAt, string? ReferenceNumber, string? ErrorMessage);
public record FileCtrRequestDto(string TransactionId, string AccountId, string AccountHolderName, decimal Amount, string Currency, DateTime TransactionDate, string TransactionType, string FilingOfficerId, string CorrelationId);
public record FileCtrResultDto(bool Success, string CtrId, string FilingStatus, DateTime FiledAt, string? ReferenceNumber, string? ErrorMessage);
public record RiskRatingRequestDto(string EntityId, string EntityType, IDictionary<string, string> RiskFactors, string CorrelationId);
public record RiskRatingResultDto(bool Success, string EntityId, string RiskRating, decimal RiskScore, IReadOnlyList<RiskFactorDto> Factors, DateTime CalculatedAt, DateTime NextReviewDate);
public record RiskFactorDto(string Factor, string Value, decimal WeightedScore, string Category);
public record CreateAlertRequestDto(string AlertType, string Severity, string EntityId, string EntityType, string Description, IDictionary<string, string> Context, string CorrelationId);
public record ComplianceAlertDto(string AlertId, string AlertType, string Severity, string Status, string EntityId, string EntityType, string Description, DateTime CreatedAt, DateTime? ResolvedAt, string? AssignedTo);
public record ResolveAlertRequestDto(string AlertId, string Resolution, string ResolvedBy, string? Notes, string CorrelationId);
public record ResolveAlertResultDto(bool Success, string AlertId, string Resolution, DateTime ResolvedAt, string? ErrorMessage);
public record CreateCaseRequestDto(string CaseType, string EntityId, string EntityName, string Description, string Priority, string AssignedTo, string CorrelationId);
public record ComplianceCaseDto(string CaseId, string CaseType, string Status, string EntityId, string EntityName, string Priority, string AssignedTo, IReadOnlyList<string> LinkedAlerts, DateTime CreatedAt, DateTime? ClosedAt);
public record WatchlistCheckRequestDto(string EntityId, string Name, string? Country, string? DateOfBirth, string CorrelationId);
public record WatchlistMatchDto(bool Success, string EntityId, bool IsMatch, IReadOnlyList<WatchlistEntryDto> Matches, DateTime CheckedAt);
public record WatchlistEntryDto(string List, string EntryId, string Name, string Category, decimal MatchScore);
public record ComplianceReportRequestDto(string ReportType, DateTime From, DateTime To, string? EntityId, string CorrelationId);
public record ComplianceReportDto(string ReportId, string ReportType, DateTime From, DateTime To, IDictionary<string, object> Summary, string ReportUrl, DateTime GeneratedAt);
public record ComplianceHealthDto(string Status, int OpenAlerts, int OpenCases, int PendingSars, int PendingCtrs, DateTime LastScreeningRun, DateTime HealthCheckedAt);
