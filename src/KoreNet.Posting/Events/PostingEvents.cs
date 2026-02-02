using KoreNet.Posting.Models;
using System.Security.Cryptography;

namespace KoreNet.Posting.Events;

/// <summary>
/// Base class for all posting events emitted to Service Bus
/// </summary>
public abstract class PostingEventBase
{
    public string EventId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N");
    public string EventType { get; set; } = string.Empty;
    public DateTime EmittedAtUtc { get; set; } = DateTime.UtcNow;
    public string Source { get; set; } = "KoreNet.Posting";
    public string Version { get; set; } = "7.7.7";
    public string? CorrelationId { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    public string AuditHash { get; set; } = string.Empty;
}

/// <summary>
/// Event emitted when a posting is applied successfully
/// </summary>
public class PostingAppliedEvent : PostingEventBase
{
    public PostingAppliedEvent()
    {
        EventType = "Posting.Applied";
    }

    public string PostingId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public PostingType Type { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public decimal BalanceBefore { get; set; }
    public decimal BalanceAfter { get; set; }
    public string PostedBy { get; set; } = string.Empty;
    public string Narrative { get; set; } = string.Empty;
    public string? CounterpartyVaultId { get; set; }
    public string? ExternalReference { get; set; }
    public string Hash { get; set; } = string.Empty;
    public string? PreviousPostingHash { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}

/// <summary>
/// Event emitted when a posting is rejected
/// </summary>
public class PostingRejectedEvent : PostingEventBase
{
    public PostingRejectedEvent()
    {
        EventType = "Posting.Rejected";
    }

    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public PostingType Type { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public PostingAdmissibility Admissibility { get; set; }
    public string RejectionReason { get; set; } = string.Empty;
    public string AttemptedBy { get; set; } = string.Empty;
    public decimal AvailableBalance { get; set; }
}

/// <summary>
/// Event emitted when balance reconciliation is performed
/// </summary>
public class ReconciliationCompletedEvent : PostingEventBase
{
    public ReconciliationCompletedEvent()
    {
        EventType = "Posting.ReconciliationCompleted";
    }

    public string ReconciliationId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public ReconciliationStatus Status { get; set; }
    public decimal ExpectedBalance { get; set; }
    public decimal ActualBalance { get; set; }
    public decimal Variance { get; set; }
    public string Currency { get; set; } = "USD";
    public int TotalDebits { get; set; }
    public int TotalCredits { get; set; }
    public decimal TotalDebitAmount { get; set; }
    public decimal TotalCreditAmount { get; set; }
    public string ReconciledBy { get; set; } = string.Empty;
}

/// <summary>
/// Event emitted when reconciliation fails
/// </summary>
public class ReconciliationFailedEvent : PostingEventBase
{
    public ReconciliationFailedEvent()
    {
        EventType = "Posting.ReconciliationFailed";
    }

    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string ErrorCode { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
    public decimal ExpectedBalance { get; set; }
    public decimal ActualBalance { get; set; }
    public decimal Variance { get; set; }
    public string Currency { get; set; } = "USD";
    public string AttemptedBy { get; set; } = string.Empty;
}

/// <summary>
/// Event emitted when admissibility check is performed
/// </summary>
public class AdmissibilityCheckedEvent : PostingEventBase
{
    public AdmissibilityCheckedEvent()
    {
        EventType = "Posting.AdmissibilityChecked";
    }

    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public PostingType Type { get; set; }
    public decimal RequestedAmount { get; set; }
    public decimal AvailableBalance { get; set; }
    public string Currency { get; set; } = "USD";
    public bool IsAdmissible { get; set; }
    public PostingAdmissibility Admissibility { get; set; }
    public string? RejectionReason { get; set; }
}

/// <summary>
/// Event emitted when balance snapshot is taken
/// </summary>
public class BalanceSnapshotEvent : PostingEventBase
{
    public BalanceSnapshotEvent()
    {
        EventType = "Posting.BalanceSnapshot";
    }

    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public decimal AvailableBalance { get; set; }
    public decimal PendingDebits { get; set; }
    public decimal PendingCredits { get; set; }
    public decimal TotalBalance { get; set; }
    public string Currency { get; set; } = "USD";
    public string LastPostingId { get; set; } = string.Empty;
    public string LastPostingHash { get; set; } = string.Empty;
    public int PostingCount { get; set; }
}
