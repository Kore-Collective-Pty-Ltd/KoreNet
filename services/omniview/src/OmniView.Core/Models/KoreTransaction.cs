namespace OmniView.Core.Models;

/// <summary>
/// Represents a KoreNet transaction for universal visibility tracking.
/// This model aggregates transaction data from various KoreNet sources
/// (SettlementTransactions, NostroTransactions, etc.) into a unified format.
/// </summary>
public sealed class KoreTransaction
{
    /// <summary>
    /// Unique identifier for the transaction.
    /// </summary>
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

    /// <summary>
    /// KoreID associated with this transaction.
    /// </summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Vault ID where the transaction originated or is associated.
    /// </summary>
    public string? VaultId { get; set; }

    /// <summary>
    /// Bank account number for the transaction.
    /// </summary>
    public string? BankAccountNumber { get; set; }

    /// <summary>
    /// Name of the bank involved in the transaction.
    /// </summary>
    public string? BankName { get; set; }

    /// <summary>
    /// SWIFT code or BIC of the bank.
    /// </summary>
    public string? BankSwift { get; set; }

    /// <summary>
    /// Name of the beneficiary receiving funds.
    /// </summary>
    public string? BeneficiaryName { get; set; }

    /// <summary>
    /// Account number of the beneficiary.
    /// </summary>
    public string? BeneficiaryAccount { get; set; }

    /// <summary>
    /// Bank name of the beneficiary.
    /// </summary>
    public string? BeneficiaryBank { get; set; }

    /// <summary>
    /// SWIFT code of the beneficiary bank.
    /// </summary>
    public string? BeneficiaryBankSwift { get; set; }

    /// <summary>
    /// Transaction amount.
    /// </summary>
    public decimal Amount { get; set; }

    /// <summary>
    /// Currency code (e.g., USD, ZAR, EUR).
    /// </summary>
    public string Currency { get; set; } = "USD";

    /// <summary>
    /// Transaction direction: "Out" (debit) or "In" (credit).
    /// </summary>
    public string Direction { get; set; } = "Out";

    /// <summary>
    /// Current status of the transaction.
    /// </summary>
    public string Status { get; set; } = "Pending";

    /// <summary>
    /// Unique End-to-End Transaction Reference (SWIFT).
    /// </summary>
    public string? Uetr { get; set; }

    /// <summary>
    /// Payment ID or reference.
    /// </summary>
    public string? PaymentId { get; set; }

    /// <summary>
    /// Settlement reference number.
    /// </summary>
    public string? SettlementReference { get; set; }

    /// <summary>
    /// SSI (Standing Settlement Instruction) key if available.
    /// </summary>
    public string? SsiKey { get; set; }

    /// <summary>
    /// Timestamp when the transaction was created.
    /// </summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Value date for the transaction.
    /// </summary>
    public DateTime? ValueDate { get; set; }

    /// <summary>
    /// Timestamp when the transaction was settled.
    /// </summary>
    public DateTime? SettledAtUtc { get; set; }

    /// <summary>
    /// Source system that originated this transaction.
    /// </summary>
    public string SourceSystem { get; set; } = "KoreNet";

    /// <summary>
    /// Transaction type (e.g., Settlement, Nostro, Card, Treasury).
    /// </summary>
    public string TransactionType { get; set; } = "Settlement";

    /// <summary>
    /// Description or purpose of the transaction.
    /// </summary>
    public string? Description { get; set; }

    /// <summary>
    /// Additional metadata as JSON string.
    /// </summary>
    public string? MetadataJson { get; set; }

    /// <summary>
    /// GL account number if posted.
    /// </summary>
    public string? GlAccount { get; set; }

    /// <summary>
    /// Whether the transaction has been posted to GL.
    /// </summary>
    public bool GlPosted { get; set; }

    /// <summary>
    /// Last error message if any.
    /// </summary>
    public string? LastError { get; set; }

    /// <summary>
    /// Number of retry attempts.
    /// </summary>
    public int RetryCount { get; set; }
}
