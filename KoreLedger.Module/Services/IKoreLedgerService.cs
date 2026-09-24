namespace KoreLedger.Module.Services;

public interface IKoreLedgerService
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();
    
    // Ledger entry operations
    Task<CreateLedgerEntryResult> CreateLedgerEntryAsync(CreateLedgerEntryRequest request, CancellationToken ct = default);
    Task<GetLedgerEntryResult> GetLedgerEntryAsync(string entryId, CancellationToken ct = default);
    Task<QueryLedgerEntriesResult> QueryLedgerEntriesAsync(QueryLedgerEntriesRequest request, CancellationToken ct = default);
    
    // Transaction logging
    Task<LogTransactionResult> LogTransactionAsync(LogTransactionRequest request, CancellationToken ct = default);
    Task<GetTransactionLogResult> GetTransactionLogAsync(string transactionId, CancellationToken ct = default);
    
    // Ledger synchronization
    Task<SyncLedgerResult> SyncLedgerAsync(SyncLedgerRequest request, CancellationToken ct = default);
    Task<GetLedgerStateResult> GetLedgerStateAsync(string ledgerId, CancellationToken ct = default);
    
    // Audit trail operations
    Task<CreateAuditEntryResult> CreateAuditEntryAsync(CreateAuditEntryRequest request, CancellationToken ct = default);
    Task<QueryAuditTrailResult> QueryAuditTrailAsync(QueryAuditTrailRequest request, CancellationToken ct = default);
    
    // Blockchain anchoring
    Task<AnchorToBlockchainResult> AnchorToBlockchainAsync(AnchorToBlockchainRequest request, CancellationToken ct = default);
    Task<VerifyAnchorResult> VerifyAnchorAsync(string anchorId, string dataHash, CancellationToken ct = default);
    
    // Reconciliation
    Task<ReconcileLedgerResult> ReconcileLedgerAsync(ReconcileLedgerRequest request, CancellationToken ct = default);
    Task<GetReconciliationStatusResult> GetReconciliationStatusAsync(string reconciliationId, CancellationToken ct = default);
}

// Common records
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);

// Ledger entry records
public record CreateLedgerEntryRequest(
    string EntryType, string AccountId, decimal Amount, string Currency,
    string DebitAccount, string CreditAccount, string Reference, string Description,
    Dictionary<string, string> Metadata);
public record CreateLedgerEntryResult(bool Success, string EntryId, string LedgerHash, DateTime CreatedAt, string? ErrorMessage);

public record GetLedgerEntryResult(
    bool Success, string EntryId, string EntryType, string AccountId, decimal Amount,
    string Currency, string DebitAccount, string CreditAccount, string Reference,
    string Description, string LedgerHash, DateTime CreatedAt, string? ErrorMessage);

public record QueryLedgerEntriesRequest(
    string? AccountId, DateTime? StartDate, DateTime? EndDate, string? EntryType,
    int PageSize, string? PageToken);
public record QueryLedgerEntriesResult(
    bool Success, List<LedgerEntryDto> Entries, string? NextPageToken, int TotalCount, string? ErrorMessage);
public record LedgerEntryDto(
    string EntryId, string EntryType, string AccountId, decimal Amount, string Currency,
    string DebitAccount, string CreditAccount, string Reference, string Description,
    string LedgerHash, DateTime CreatedAt);

// Transaction logging records
public record LogTransactionRequest(
    string TransactionId, string TransactionType, string SourceAccount, string DestinationAccount,
    decimal Amount, string Currency, string Status, Dictionary<string, string> Metadata);
public record LogTransactionResult(bool Success, string LogId, string TransactionHash, DateTime LoggedAt, string? ErrorMessage);

public record GetTransactionLogResult(bool Success, List<TransactionLogEntryDto> Logs, string? ErrorMessage);
public record TransactionLogEntryDto(
    string LogId, string TransactionId, string TransactionType, string Status,
    string TransactionHash, DateTime LoggedAt);

// Ledger synchronization records
public record SyncLedgerRequest(
    string TargetSystem,
    string? LastSyncHash,
    int BatchSize,
    Dictionary<string, string>? Metadata = null);
public record SyncLedgerResult(bool Success, int EntriesSynced, string NewSyncHash, DateTime SyncedAt, bool HasMore, string? ErrorMessage);

public record GetLedgerStateResult(
    bool Success, string LedgerId, string CurrentHash, long EntryCount,
    DateTime? LastEntryAt, string State, string? ErrorMessage);

// Audit trail records
public record CreateAuditEntryRequest(
    string Action, string ActorId, string ResourceType, string ResourceId,
    string? OldValue, string? NewValue, string? IpAddress, Dictionary<string, string> Context);
public record CreateAuditEntryResult(bool Success, string AuditId, string AuditHash, DateTime CreatedAt, string? ErrorMessage);

public record QueryAuditTrailRequest(
    string? ResourceType, string? ResourceId, string? ActorId,
    DateTime? StartDate, DateTime? EndDate, int PageSize, string? PageToken);
public record QueryAuditTrailResult(
    bool Success, List<AuditEntryDto> Entries, string? NextPageToken, int TotalCount, string? ErrorMessage);
public record AuditEntryDto(
    string AuditId, string Action, string ActorId, string ResourceType, string ResourceId,
    string? OldValue, string? NewValue, string? IpAddress, string AuditHash, DateTime CreatedAt);

// Blockchain anchoring records
public record AnchorToBlockchainRequest(string DataHash, string Chain, string AnchorType, Dictionary<string, string> Metadata);
public record AnchorToBlockchainResult(
    bool Success, string AnchorId, string TransactionHash, string BlockNumber,
    DateTime AnchoredAt, string? ErrorMessage);

public record VerifyAnchorResult(
    bool Success, bool IsValid, string AnchorId, string TransactionHash,
    string BlockNumber, DateTime VerifiedAt, string? ErrorMessage);

// Reconciliation records
public record ReconcileLedgerRequest(
    string SourceLedger,
    string TargetLedger,
    DateTime StartDate,
    DateTime EndDate,
    Dictionary<string, string>? Metadata = null);
public record ReconcileLedgerResult(
    bool Success, string ReconciliationId, int MatchedEntries, int UnmatchedEntries,
    List<string> Discrepancies, DateTime ReconciledAt, string? ErrorMessage);

public record GetReconciliationStatusResult(
    bool Success, string ReconciliationId, string Status, int ProgressPercent,
    int MatchedEntries, int UnmatchedEntries, DateTime StartedAt, DateTime? CompletedAt, string? ErrorMessage);
