namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Event emitted when ledger operations occur (postings, balance updates, etc.).
/// Published to: ledger-events topic
/// </summary>
public class LedgerEvent : BaseEvent
{
    public override string EventType => "LedgerEvent";

    /// <summary>
    /// Type of ledger operation.
    /// </summary>
    public LedgerOperationType OperationType { get; set; }

    /// <summary>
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
    /// Amount of the ledger entry (positive for credits, negative for debits).
    /// </summary>
    public decimal Amount { get; set; }

    /// <summary>
    /// Currency code (ISO 4217).
    /// </summary>
    public string Currency { get; set; } = "USD";

    /// <summary>
    /// Balance after the operation.
    /// </summary>
    public decimal? BalanceAfter { get; set; }

    /// <summary>
    /// Debit/Credit indicator.
    /// </summary>
    public DebitCreditIndicator DebitCredit { get; set; }

    /// <summary>
    /// Transaction reference (UETR, TRN, etc.).
    /// </summary>
    public string? TransactionReference { get; set; }

    /// <summary>
    /// Counterparty account ID for double-entry bookkeeping.
    /// </summary>
    public string? CounterpartyAccountId { get; set; }

    /// <summary>
    /// General Ledger code for the posting.
    /// </summary>
    public string? GLCode { get; set; }

    /// <summary>
    /// Posting status.
    /// </summary>
    public PostingStatus Status { get; set; }

    /// <summary>
    /// Value date for the posting.
    /// </summary>
    public DateTime? ValueDate { get; set; }

    /// <summary>
    /// Narrative/description for the entry.
    /// </summary>
    public string? Narrative { get; set; }

    /// <summary>
    /// Ledger sync targets that should receive this event.
    /// </summary>
    public List<string> SyncTargets { get; set; } = new();
}

public enum LedgerOperationType
{
    PostingCreated,
    PostingApplied,
    PostingReversed,
    BalanceUpdated,
    AccountOpened,
    AccountClosed,
    ReconciliationCompleted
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
    Failed
}
