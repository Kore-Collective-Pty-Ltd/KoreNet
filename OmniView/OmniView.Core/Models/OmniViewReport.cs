using System;
using System.Collections.Generic;

namespace OmniView.Core.Models
{
        public class OmniViewReport
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            public string JobRunId { get; set; } = string.Empty;
            public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
            public DateTime DateFrom { get; set; }
            public DateTime DateTo { get; set; }
        
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
            public int TransactionsProcessed { get; set; }
            public int VisibilityEnforcements { get; set; }
            public int AnchorsCreated { get; set; }
            public int ReportsGenerated { get; set; }
            public TimeSpan Duration { get; set; }
        
            public OmniViewSummary Summary { get; set; } = new();
            public List<AccountReport> AccountReports { get; set; } = new();
            public List<TransactionUnified> Transactions { get; set; } = new();
            public List<TransactionUnified> AllTransactions { get; set; } = new();
            public List<VisibilityEnforcementResult> EnforcementResults { get; set; } = new();
            public List<AnchorRecord> Anchors { get; set; } = new();
            public List<AnchorRecord> AnchorRecords { get; set; } = new();
            public List<UvEventRecord> UvEvents { get; set; } = new();
            public List<ExceptionRecord> Exceptions { get; set; } = new();
        
            public DataSourceSummary DataSourceSummary { get; set; } = new();
            public ReconciliationSummary ReconciliationSummary { get; set; } = new();
            public ComplianceSummary ComplianceSummary { get; set; } = new();
        
            public List<OmniViewAuditEntry> AuditTrail { get; set; } = new();
        }

        public class OmniViewSummary
        {
            public int TotalTransactions { get; set; }
            public int TransactionsProcessed { get; set; }
            public int TransactionsVisible { get; set; }
            public int TransactionsDependable { get; set; }
            public int TransactionsAvailable { get; set; }
            public int TransactionsSpendable { get; set; }
            public int TransactionsOnHold { get; set; }
            public int TransactionsWithConflicts { get; set; }
            public int TransactionsAnchored { get; set; }
        
            public int VisibleTransactions { get; set; }
            public int DependableTransactions { get; set; }
            public int AvailableTransactions { get; set; }
            public int SpendableTransactions { get; set; }
        
            public decimal TotalInboundValue { get; set; }
            public decimal TotalOutboundValue { get; set; }
            public decimal TotalInternalValue { get; set; }
            public decimal TotalInboundAmount { get; set; }
            public decimal TotalOutboundAmount { get; set; }
            public string PrimaryCurrency { get; set; } = "USD";
        
            public int TotalAccounts { get; set; }
            public int UniqueAccounts { get; set; }
            public int AccountsWithVisibleFunds { get; set; }
            public int AccountsWithAvailableFunds { get; set; }
            public int AccountsWithSpendableFunds { get; set; }
        
            public int DataSourcesQueried { get; set; }
            public int DataSourcesSuccessful { get; set; }
            public int DataSourcesFailed { get; set; }
            public int DataSourcesUsed { get; set; }
        
            public TimeSpan ProcessingDuration { get; set; }
            public DateTime ProcessingStartedAt { get; set; }
            public DateTime ProcessingCompletedAt { get; set; }
        }

        public class AccountReport
        {
            public string AccountId { get; set; } = string.Empty;
            public string AccountType { get; set; } = string.Empty;
            public string? KoreId { get; set; }
            public string? VaultId { get; set; }
            public string? Iban { get; set; }
            public string? WalletAddress { get; set; }
            public string? CardToken { get; set; }
        
            public string AccountName { get; set; } = string.Empty;
            public string? BankName { get; set; }
            public string? BankSwift { get; set; }
            public string? Jurisdiction { get; set; }
        
            public DateTime ReportGeneratedAt { get; set; } = DateTime.UtcNow;
            public int TotalTransactions { get; set; }
        
            public decimal TotalBalance { get; set; }
            public decimal VisibleBalance { get; set; }
            public decimal DependableBalance { get; set; }
            public decimal AvailableBalance { get; set; }
            public decimal SpendableBalance { get; set; }
            public decimal OnHoldBalance { get; set; }
            public string Currency { get; set; } = "USD";
        
            public List<TransactionUnified> Transactions { get; set; } = new();
            public List<VisibilityEnforcementResult> EnforcementResults { get; set; } = new();
            public List<BalanceSnapshot> BalanceHistory { get; set; } = new();
        
            public AccountComplianceStatus ComplianceStatus { get; set; } = new();
        }

    public class BalanceSnapshot
    {
        public DateTime Timestamp { get; set; }
        public decimal TotalBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal SpendableBalance { get; set; }
        public string Currency { get; set; } = "USD";
        public string? TriggeringTransactionId { get; set; }
    }

    public class AccountComplianceStatus
    {
        public bool IsCompliant { get; set; } = true;
        public string OverallStatus { get; set; } = "COMPLIANT";
        public bool AmlCleared { get; set; } = true;
        public bool KycVerified { get; set; } = true;
        public bool SanctionsCleared { get; set; } = true;
        public List<string> ComplianceFlags { get; set; } = new();
        public DateTime LastCheckedAt { get; set; } = DateTime.UtcNow;
    }

        public class VisibilityEnforcementResult
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            public string TransactionId { get; set; } = string.Empty;
            public string AccountId { get; set; } = string.Empty;
        
            public VisibilityState PreviousState { get; set; }
            public VisibilityState TargetState { get; set; }
            public VisibilityState NewState { get; set; }
            public bool StateChanged { get; set; }
        
            public string EnforcementType { get; set; } = string.Empty;
            public string EnforcementLevel { get; set; } = string.Empty;
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
                        public string? LickSignature { get; set; }
                        public Interfaces.LickLevel? LickLevel { get; set; }
                        public string? LickSignerId { get; set; }
        
            public DateTime EnforcedAt { get; set; } = DateTime.UtcNow;
            public string EnforcedBy { get; set; } = "OmniViewVisibilityService";
        }

        public class AnchorRecord
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            public string TransactionId { get; set; } = string.Empty;
            public string AnchorType { get; set; } = string.Empty;
        
            public string Hash { get; set; } = string.Empty;
            public string AnchorHash { get; set; } = string.Empty;
            public string? BlockchainNetwork { get; set; }
            public string? BlockchainTxHash { get; set; }
            public long? BlockNumber { get; set; }
        
            public string? UllRid { get; set; }
            public bool UllBroadcasted { get; set; }
            public bool UllAnchored { get; set; }
            public bool BlockchainAnchored { get; set; }
            public List<string> UllTargets { get; set; } = new();
        
            public DateTime AnchoredAt { get; set; } = DateTime.UtcNow;
            public string AnchoredBy { get; set; } = string.Empty;
            public bool Permanent { get; set; } = true;
        }

    public class UvEventRecord
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string EventType { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string? AccountId { get; set; }
        
        public string Payload { get; set; } = string.Empty;
        public string? Signature { get; set; }
        
        public DateTime EmittedAt { get; set; } = DateTime.UtcNow;
        public string EmittedBy { get; set; } = string.Empty;
        public List<string> BroadcastTargets { get; set; } = new();
        public Dictionary<string, bool> BroadcastStatus { get; set; } = new();
    }

    public class ExceptionRecord
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string ExceptionType { get; set; } = string.Empty;
        public string Severity { get; set; } = "Warning";
        
        public string? TransactionId { get; set; }
        public string? AccountId { get; set; }
        public string? DataSource { get; set; }
        
        public string Message { get; set; } = string.Empty;
        public string? StackTrace { get; set; }
        public Dictionary<string, object> Context { get; set; } = new();
        
        public bool Resolved { get; set; }
        public string? Resolution { get; set; }
        public DateTime? ResolvedAt { get; set; }
        
        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
    }

    public class DataSourceSummary
    {
        public List<DataSourceResult> SourceResults { get; set; } = new();
        public int TotalSourcesConfigured { get; set; }
        public int TotalSourcesEnabled { get; set; }
        public int TotalSourcesQueried { get; set; }
        public int TotalSourcesSuccessful { get; set; }
        public int TotalSourcesFailed { get; set; }
        public int TotalRecordsIngested { get; set; }
    }

    public class DataSourceResult
    {
        public string SourceName { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty;
        public bool Enabled { get; set; }
        public bool Queried { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int RecordsIngested { get; set; }
        public TimeSpan QueryDuration { get; set; }
        public DateTime QueriedAt { get; set; }
    }

    public class ReconciliationSummary
    {
        public int TotalReconciled { get; set; }
        public int MatchedExactly { get; set; }
        public int MatchedWithDifferences { get; set; }
        public int Unmatched { get; set; }
        public int ConflictsDetected { get; set; }
        public int ConflictsResolved { get; set; }
        public List<ReconciliationConflict> UnresolvedConflicts { get; set; } = new();
    }

    public class ReconciliationConflict
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string TransactionId { get; set; } = string.Empty;
        public string Field { get; set; } = string.Empty;
        public List<SourceValue> SourceValues { get; set; } = new();
        public string? RecommendedResolution { get; set; }
    }

    public class SourceValue
    {
        public string SourceName { get; set; } = string.Empty;
        public object? Value { get; set; }
        public DateTime ReportedAt { get; set; }
    }

    public class ComplianceSummary
    {
        public int TotalChecked { get; set; }
        public int Compliant { get; set; }
        public int NonCompliant { get; set; }
        public int PendingReview { get; set; }
        
        public int AmlCleared { get; set; }
        public int AmlFlagged { get; set; }
        public int KycVerified { get; set; }
        public int KycPending { get; set; }
        public int SanctionsCleared { get; set; }
        public int SanctionsFlagged { get; set; }
        
        public List<ComplianceFlag> ActiveFlags { get; set; } = new();
    }

    public class ComplianceFlag
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string FlagType { get; set; } = string.Empty;
        public string Severity { get; set; } = "Warning";
        public string? TransactionId { get; set; }
        public string? AccountId { get; set; }
        public string Description { get; set; } = string.Empty;
        public string? RecommendedAction { get; set; }
        public DateTime FlaggedAt { get; set; } = DateTime.UtcNow;
    }

    public class OmniViewAuditEntry
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string Operation { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public string Actor { get; set; } = "OmniViewSystem";
        public Dictionary<string, object> Details { get; set; } = new();
    }
}
