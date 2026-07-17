namespace ULL.Module.Services;

public interface IULLService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Ledger Operations
    Task<LedgerEntry> CreateEntryAsync(CreateEntryRequest request);
    Task<LedgerEntry> GetEntryAsync(string entryId);
    Task<IEnumerable<LedgerEntry>> GetEntriesAsync(LedgerQuery query);
    Task<bool> UpdateEntryAsync(string entryId, EntryUpdate update);
    Task<bool> VoidEntryAsync(string entryId, string reason);
    Task<LedgerBalance> GetBalanceAsync(string accountId, string? currency = null);
    
    // Broadcasting
    Task<BroadcastResult> BroadcastAsync(BroadcastRequest request);
    Task<BroadcastStatus> GetBroadcastStatusAsync(string broadcastId);
    Task<IEnumerable<BroadcastRecord>> GetBroadcastHistoryAsync(BroadcastQuery query);
    Task<bool> RetryBroadcastAsync(string broadcastId);
    
    // Account Management
    Task<LedgerAccount> CreateAccountAsync(CreateAccountRequest request);
    Task<LedgerAccount> GetAccountAsync(string accountId);
    Task<IEnumerable<LedgerAccount>> ListAccountsAsync(AccountQuery query);
    Task<bool> UpdateAccountAsync(string accountId, AccountUpdate update);
    Task<bool> FreezeAccountAsync(string accountId, string reason);
    Task<bool> UnfreezeAccountAsync(string accountId);
    Task<AccountStatement> GetAccountStatementAsync(string accountId, DateTime from, DateTime to);
    
    // Compliance & Visibility
    Task<ComplianceStatus> GetComplianceStatusAsync(string transactionId);
    Task<IEnumerable<ComplianceStatus>> GetPendingComplianceAsync();
    Task<bool> UpdateComplianceStatusAsync(string transactionId, ComplianceUpdate update);
    Task<VisibilityDashboard> GetVisibilityDashboardAsync();
    Task<TransactionVisibility> GetTransactionVisibilityAsync(string transactionId);
    
    // Settlement Tracking
    Task<SettlementStatus> GetSettlementStatusAsync(string settlementId);
    Task<IEnumerable<SettlementStatus>> GetPendingSettlementsAsync();
    Task<bool> UpdateSettlementStatusAsync(string settlementId, SettlementUpdate update);
    Task<SettlementReport> GenerateSettlementReportAsync(DateTime from, DateTime to);
    
    // Reconciliation
    Task<ReconciliationResult> ReconcileAsync(ReconciliationRequest request);
    Task<IEnumerable<ReconciliationDiscrepancy>> GetDiscrepanciesAsync(ReconciliationQuery query);
    Task<bool> ResolveDiscrepancyAsync(string discrepancyId, DiscrepancyResolution resolution);
    Task<ReconciliationReport> GenerateReconciliationReportAsync(DateTime from, DateTime to);
    
    // Audit Trail
    Task<IEnumerable<AuditEntry>> GetAuditTrailAsync(AuditQuery query);
    Task<bool> LogAuditEntryAsync(AuditEntry entry);
}

// Ledger Types
public record CreateEntryRequest(string AccountId, EntryType Type, decimal Amount, string Currency, string Reference, Dictionary<string, object>? Metadata = null);
public record LedgerEntry(string EntryId, string AccountId, EntryType Type, decimal Amount, string Currency, string Reference, EntryStatus Status, DateTime CreatedAt, DateTime? PostedAt, Dictionary<string, object>? Metadata);
public record LedgerQuery(string? AccountId = null, EntryType? Type = null, EntryStatus? Status = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record EntryUpdate(EntryStatus? Status = null, Dictionary<string, object>? Metadata = null);
public record LedgerBalance(string AccountId, string Currency, decimal Available, decimal Pending, decimal Outstanding, decimal Total, DateTime AsOf);
public enum EntryType { Credit, Debit, Transfer, Adjustment, Fee, Interest }
public enum EntryStatus { Pending, Posted, Voided, Reversed }

// Broadcasting Types
public record BroadcastRequest(string TransactionId, IEnumerable<string> TargetSystems, BroadcastPriority Priority = BroadcastPriority.Normal, Dictionary<string, object>? Payload = null);
public record BroadcastResult(string BroadcastId, string TransactionId, IEnumerable<SystemBroadcastResult> Results, DateTime BroadcastedAt);
public record SystemBroadcastResult(string SystemId, bool Success, string? ErrorMessage, TimeSpan Latency);
public record BroadcastStatus(string BroadcastId, string TransactionId, BroadcastState State, IEnumerable<SystemBroadcastResult> Results, DateTime CreatedAt, DateTime? CompletedAt);
public record BroadcastRecord(string BroadcastId, string TransactionId, BroadcastState State, int SuccessCount, int FailureCount, DateTime BroadcastedAt);
public record BroadcastQuery(BroadcastState? State = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public enum BroadcastPriority { Low, Normal, High, Critical }
public enum BroadcastState { Pending, InProgress, Completed, PartialFailure, Failed }

// Account Types
public record CreateAccountRequest(string AccountName, string AccountType, string Currency, string? ParentAccountId = null, Dictionary<string, object>? Metadata = null);
public record LedgerAccount(string AccountId, string AccountName, string AccountType, string Currency, AccountState State, decimal Balance, DateTime CreatedAt, string? ParentAccountId, Dictionary<string, object>? Metadata);
public record AccountQuery(string? AccountType = null, AccountState? State = null, string? Currency = null, int Limit = 100);
public record AccountUpdate(string? AccountName = null, Dictionary<string, object>? Metadata = null);
public record AccountStatement(string AccountId, string AccountName, string Currency, decimal OpeningBalance, decimal ClosingBalance, IEnumerable<StatementEntry> Entries, DateTime From, DateTime To);
public record StatementEntry(string EntryId, DateTime Date, string Description, decimal Debit, decimal Credit, decimal Balance);
public enum AccountState { Active, Frozen, Closed }

// Compliance Types
public record ComplianceStatus(string TransactionId, ComplianceState State, IEnumerable<ComplianceCheck> Checks, DateTime LastUpdated, string? BlockingReason);
public record ComplianceCheck(string CheckId, string CheckType, bool Passed, string? Message, DateTime CheckedAt);
public record ComplianceUpdate(ComplianceState State, string? Reason = null, Dictionary<string, object>? Details = null);
public enum ComplianceState { Pending, Approved, Rejected, ManualReview, Escalated }

// Visibility Types
public record VisibilityDashboard(int TotalTransactions, int PendingTransactions, int CompletedTransactions, int FailedTransactions, decimal TotalVolume, DateTime AsOf);
public record TransactionVisibility(string TransactionId, VisibilityState State, IEnumerable<VisibilityStage> Stages, DateTime LastUpdated);
public record VisibilityStage(string StageName, VisibilityState State, DateTime? EnteredAt, DateTime? CompletedAt, string? Message);
public enum VisibilityState { Visible, Dependable, Available, Spendable, Blocked }

// Settlement Types
public record SettlementStatus(string SettlementId, string TransactionId, SettlementState State, decimal Amount, string Currency, DateTime CreatedAt, DateTime? SettledAt, string? ErrorMessage);
public record SettlementUpdate(SettlementState State, string? Reference = null, string? ErrorMessage = null);
public record SettlementReport(DateTime From, DateTime To, int TotalSettlements, int SuccessfulSettlements, int FailedSettlements, decimal TotalAmount, IEnumerable<SettlementSummary> ByStatus);
public record SettlementSummary(SettlementState State, int Count, decimal Amount);
public enum SettlementState { Pending, Processing, Settled, Failed, Cancelled }

// Reconciliation Types
public record ReconciliationRequest(string SourceSystem, string TargetSystem, DateTime From, DateTime To);
public record ReconciliationResult(string ReconciliationId, string SourceSystem, string TargetSystem, int MatchedCount, int DiscrepancyCount, DateTime ExecutedAt);
public record ReconciliationDiscrepancy(string DiscrepancyId, string ReconciliationId, string TransactionId, DiscrepancyType Type, decimal? ExpectedAmount, decimal? ActualAmount, string Description, DiscrepancyState State);
public record ReconciliationQuery(DiscrepancyState? State = null, DiscrepancyType? Type = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record DiscrepancyResolution(string ResolvedBy, string Resolution, Dictionary<string, object>? Details = null);
public record ReconciliationReport(DateTime From, DateTime To, int TotalReconciliations, int TotalDiscrepancies, int ResolvedDiscrepancies, IEnumerable<ReconciliationSummary> BySystem);
public record ReconciliationSummary(string System, int Matched, int Discrepancies);
public enum DiscrepancyType { Missing, Duplicate, AmountMismatch, StatusMismatch, Other }
public enum DiscrepancyState { Open, Investigating, Resolved, Accepted }

// Audit Types
public record AuditEntry(string AuditId, string EntityType, string EntityId, string Action, string PerformedBy, DateTime Timestamp, Dictionary<string, object>? Before = null, Dictionary<string, object>? After = null);
public record AuditQuery(string? EntityType = null, string? EntityId = null, string? Action = null, DateTime? From = null, DateTime? To = null, int Limit = 100);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveAccounts, long TotalEntries);
