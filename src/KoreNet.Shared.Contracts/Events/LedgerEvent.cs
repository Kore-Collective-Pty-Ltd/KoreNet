namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Event emitted when ledger operations occur (postings, balance updates, etc.).
/// Published to: ledger-events topic
/// </summary>
public class LedgerEvent : BaseEvent
{
    public new string EventType => "LedgerEvent";

    /// <summary>
    /// Type of ledger operation.
    /// </summary>
    public LedgerOperationType OperationType { get; set; }

    /// <summary>
    /// Ledger entry ID.
    /// </summary>
    public string? EntryId { get; set; }
    /// Ledger entry ID for the operation.
    /// </summary>
    public string? LedgerEntryId { get; set; }

    /// <summary>
    /// Account ID affected by the operation.
    /// </summary>
    public string AccountId { get; set; } = string.Empty;

    /// <summary>
    /// Vault ID associated with the account.
    /// </summary>
    public string? VaultId { get; set; }

    /// <summary>
    /// KoreID of the account owner.
    /// </summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Amount of the transaction.
    /// </summary>
    public decimal Amount { get; set; }

    /// <summary>
    /// Currency code (ISO 4217).
    /// </summary>
    public string Currency { get; set; } = "USD";

    /// <summary>
    /// Debit/Credit indicator.
    /// </summary>
    public DebitCreditIndicator DebitCredit { get; set; }

    /// <summary>
    /// Balance before the operation.
    /// </summary>
    public decimal? BalanceBefore { get; set; }

    /// <summary>
    /// Balance after the operation.
    /// </summary>
    public decimal? BalanceAfter { get; set; }

    /// <summary>
    /// Transaction reference.
    /// </summary>
    public string? TransactionReference { get; set; }

    /// <summary>
    /// UETR for SWIFT transactions.
    /// </summary>
    public string? Uetr { get; set; }

    /// <summary>
    /// Narrative/description of the transaction.
    /// </summary>
    public string? Narrative { get; set; }

    /// <summary>
    /// Value date of the transaction.
    /// </summary>
    public DateTimeOffset? ValueDate { get; set; }

    /// <summary>
    /// Posting status.
    /// </summary>
    public PostingStatus Status { get; set; }

    /// <summary>
    /// Genesis hash for audit trail.
    /// </summary>
    public string? GenesisHash { get; set; }
}

public enum LedgerOperationType
{
    Credit,
    Debit,
    Transfer,
    Reversal,
    Adjustment,
    Opening,
    Closing,
    Interest,
    Fee
}

public enum DebitCreditIndicator
{
    Debit,
    Credit
}

public enum PostingStatus
{
    Pending,
    Posted,
    Settled,
    Reversed,
    Failed,
    OnHold
}
