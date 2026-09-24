namespace KoreAudit.Module.Services;

/// <summary>
/// Sovereign audit writer — immutable, append-only audit trail for all KoreNet
/// operations. Every entry is LICK-signed, correlated, and published to the
/// Service Bus audit stream. NEVER modify or delete existing entries.
/// </summary>
public interface ISovereignAuditWriterService
{
    // Core Audit Writing
    Task<AuditWriteResultDto> WriteAuditEntryAsync(AuditEntryRequestDto request, CancellationToken cancellationToken = default);
    Task<AuditWriteResultDto> WritePaymentAuditAsync(PaymentAuditRequestDto request, CancellationToken cancellationToken = default);
    Task<AuditWriteResultDto> WriteSettlementAuditAsync(SettlementAuditRequestDto request, CancellationToken cancellationToken = default);
    Task<AuditWriteResultDto> WriteVaultAuditAsync(VaultAuditWriteRequestDto request, CancellationToken cancellationToken = default);
    Task<AuditWriteResultDto> WriteComplianceAuditAsync(ComplianceAuditRequestDto request, CancellationToken cancellationToken = default);
    Task<AuditWriteResultDto> WriteAdminActionAuditAsync(AdminActionAuditRequestDto request, CancellationToken cancellationToken = default);

    // Audit Query
    Task<AuditQueryResultDto> QueryAuditTrailAsync(AuditQueryRequestDto request, CancellationToken cancellationToken = default);
    Task<AuditEntryDto?> GetAuditEntryAsync(string entryId, CancellationToken cancellationToken = default);
    Task<AuditSummaryDto> GetAuditSummaryAsync(string entityId, string entityType, DateTime from, DateTime to, CancellationToken cancellationToken = default);

    // Integrity Verification
    Task<AuditIntegrityResultDto> VerifyAuditIntegrityAsync(string entityId, string entityType, DateTime from, DateTime to, CancellationToken cancellationToken = default);
    Task<AuditIntegrityResultDto> VerifyEntrySignatureAsync(string entryId, CancellationToken cancellationToken = default);
    Task<AuditChainHashDto> GetAuditChainHashAsync(string entityType, DateTime date, CancellationToken cancellationToken = default);
}

/// <summary>
/// Compliance audit trail — specific to regulatory compliance events,
/// SARB reporting, FICA checks, and KYC/AML records.
/// </summary>
public interface IComplianceAuditTrailService
{
    Task<ComplianceAuditResultDto> RecordKycCheckAsync(KycCheckAuditRequestDto request, CancellationToken cancellationToken = default);
    Task<ComplianceAuditResultDto> RecordAmlScreeningAsync(AmlScreeningAuditRequestDto request, CancellationToken cancellationToken = default);
    Task<ComplianceAuditResultDto> RecordSanctionsCheckAsync(SanctionsCheckAuditRequestDto request, CancellationToken cancellationToken = default);
    Task<ComplianceAuditResultDto> RecordRegulatoryFilingAsync(RegulatoryFilingAuditRequestDto request, CancellationToken cancellationToken = default);
    Task<ComplianceReportDto> GenerateSarbComplianceReportAsync(string entityId, DateTime reportDate, CancellationToken cancellationToken = default);
    Task<ComplianceReportDto> GenerateFicaComplianceReportAsync(string entityId, DateTime from, DateTime to, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record AuditEntryRequestDto(
    string EntityId,
    string EntityType,
    string OperationType,
    string PerformedBy,
    string CorrelationId,
    string? KoreId,
    string? Uetr,
    string? IpAddress,
    string Description,
    Dictionary<string, object> Before,
    Dictionary<string, object> After,
    Dictionary<string, string> Metadata
);

public record PaymentAuditRequestDto(string PaymentId, string CorrelationId, string Status, string FromKoreId, string ToKoreId, decimal Amount, string Currency, string Rail, string PerformedBy, Dictionary<string, object> Details);
public record SettlementAuditRequestDto(string SettlementId, string CorrelationId, string Status, decimal GrossAmount, decimal NetAmount, string Currency, string Corridor, string PerformedBy, Dictionary<string, object> Details);
public record VaultAuditWriteRequestDto(string VaultId, string CorrelationId, string OperationType, decimal? Amount, string? Currency, string PerformedBy, string[] Signers, Dictionary<string, object> Details);
public record ComplianceAuditRequestDto(string EntityId, string CorrelationId, string CheckType, string Outcome, string PerformedBy, string RegBody, Dictionary<string, object> Details);
public record AdminActionAuditRequestDto(string AdminId, string CorrelationId, string Action, string TargetEntityId, string TargetEntityType, string Reason, string IpAddress, Dictionary<string, object> Details);

public record AuditWriteResultDto(bool Success, string EntryId, string LickSignature, DateTime Timestamp, string CorrelationId);
public record AuditEntryDto(string EntryId, string EntityId, string EntityType, string OperationType, string PerformedBy, DateTime Timestamp, string LickSignature, Dictionary<string, object> Before, Dictionary<string, object> After, Dictionary<string, string> Metadata);
public record AuditQueryRequestDto(string? EntityId, string? EntityType, string? OperationType, string? PerformedBy, DateTime? From, DateTime? To, int Page, int PageSize);
public record AuditQueryResultDto(AuditEntryDto[] Entries, int TotalCount, int Page, int PageSize, DateTime QueryAt);
public record AuditSummaryDto(string EntityId, string EntityType, int TotalEntries, DateTime FirstEntry, DateTime LastEntry, Dictionary<string, int> ByOperationType);
public record AuditIntegrityResultDto(bool IsIntact, string EntityId, int EntriesVerified, int EntriesFailed, string[] FailedEntryIds, DateTime VerifiedAt);
public record AuditChainHashDto(string EntityType, DateTime Date, string ChainHash, int EntryCount, DateTime ComputedAt);

public record KycCheckAuditRequestDto(string EntityId, string KycLevel, string Outcome, string ProviderId, string PerformedBy, string CorrelationId, Dictionary<string, object> Details);
public record AmlScreeningAuditRequestDto(string EntityId, string ScreeningType, string Outcome, string[] MatchedLists, string PerformedBy, string CorrelationId, Dictionary<string, object> Details);
public record SanctionsCheckAuditRequestDto(string EntityId, string[] ListsChecked, bool IsSanctioned, string PerformedBy, string CorrelationId, Dictionary<string, object> Details);
public record RegulatoryFilingAuditRequestDto(string EntityId, string FilingType, string RegulatoryBody, string FilingId, string Status, string PerformedBy, string CorrelationId);
public record ComplianceAuditResultDto(bool Success, string RecordId, string Status, string CorrelationId, DateTime Timestamp);
public record ComplianceReportDto(string EntityId, string ReportType, DateTime ReportDate, bool IsCompliant, string[] Findings, string[] Recommendations, Dictionary<string, object> ReportData);
