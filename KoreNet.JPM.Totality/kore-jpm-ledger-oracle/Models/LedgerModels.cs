using System;
using System.Collections.Generic;

namespace KoreNet.JPM.LedgerOracle.Models
{
    public enum EntryType
    {
        Debit,
        Credit
    }

    public enum EntryStatus
    {
        Pending,
        Posted,
        Reversed,
        Cancelled
    }

    public enum HoldType
    {
        Regulatory,
        Compliance,
        Fraud,
        Settlement,
        Administrative
    }

    public enum HoldStatus
    {
        Active,
        Released,
        Expired,
        Converted
    }

    public enum APOState
    {
        PENDING = 0,
        VISIBLE = 1,
        DEPENDABLE = 2,
        AVAILABLE = 3,
        SPENDABLE = 4
    }

    public class LedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public EntryType EntryType { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Description { get; set; }
        public string? Reference { get; set; }
        public DateTime ValueDate { get; set; }
        public DateTime PostedAt { get; set; }
        public EntryStatus Status { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class LedgerEntryRequest
    {
        public string AccountId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public EntryType EntryType { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Description { get; set; }
        public string? Reference { get; set; }
        public DateTime? ValueDate { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class LedgerEntryResult
    {
        public bool Success { get; set; }
        public string EntryId { get; set; } = string.Empty;
        public LedgerEntry? Entry { get; set; }
        public DateTime PostedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class DualEntryRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string DebitAccountId { get; set; } = string.Empty;
        public string CreditAccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Description { get; set; }
        public DateTime? ValueDate { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class DualEntryResult
    {
        public bool Success { get; set; }
        public string DualEntryId { get; set; } = string.Empty;
        public LedgerEntry? DebitEntry { get; set; }
        public LedgerEntry? CreditEntry { get; set; }
        public DateTime PostedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LedgerQuery
    {
        public string AccountId { get; set; } = string.Empty;
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public string? Currency { get; set; }
        public EntryType? EntryType { get; set; }
        public int? Limit { get; set; }
        public int? Offset { get; set; }
    }

    public class LedgerQueryResult
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public List<LedgerEntry>? Entries { get; set; }
        public int TotalCount { get; set; }
        public DateTime QueryExecutedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class AccountBalance
    {
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public decimal AvailableBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public decimal HeldBalance { get; set; }
        public decimal TotalBalance { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class LedgerBalanceResult
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public AccountBalance? Balance { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class StatementRequest
    {
        public string AccountId { get; set; } = string.Empty;
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public string? Currency { get; set; }
    }

    public class LedgerStatement
    {
        public string StatementId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public decimal OpeningBalance { get; set; }
        public decimal ClosingBalance { get; set; }
        public decimal TotalDebits { get; set; }
        public decimal TotalCredits { get; set; }
        public List<LedgerEntry> Entries { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class LedgerStatementResult
    {
        public bool Success { get; set; }
        public string StatementId { get; set; } = string.Empty;
        public LedgerStatement? Statement { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class HoldRequest
    {
        public string AccountId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public HoldType HoldType { get; set; }
        public string? Reason { get; set; }
        public DateTime? ExpiresAt { get; set; }
    }

    public class LedgerHold
    {
        public string HoldId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public HoldType HoldType { get; set; }
        public string? Reason { get; set; }
        public DateTime PlacedAt { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public DateTime? ReleasedAt { get; set; }
        public HoldStatus Status { get; set; }
    }

    public class LedgerHoldResult
    {
        public bool Success { get; set; }
        public string HoldId { get; set; } = string.Empty;
        public LedgerHold? Hold { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class APOStateRecord
    {
        public string TransactionId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public APOState CurrentState { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime LastTransitionAt { get; set; }
        public DateTime EstimatedSpendableAt { get; set; }
        public List<APOStateTransition>? StateHistory { get; set; }
    }

    public class APOStateTransition
    {
        public APOState FromState { get; set; }
        public APOState ToState { get; set; }
        public DateTime TransitionedAt { get; set; }
        public string? Reason { get; set; }
    }

    public class APOStateResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public APOState CurrentState { get; set; }
        public APOState? PreviousState { get; set; }
        public APOStateRecord? StateRecord { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class APOStateMetrics
    {
        public string AccountId { get; set; } = string.Empty;
        public int TotalTransactions { get; set; }
        public Dictionary<APOState, int> StateDistribution { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }
}
