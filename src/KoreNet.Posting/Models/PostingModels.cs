using System.Text.Json.Serialization;

namespace KoreNet.Posting.Models;

/// <summary>
/// Phase 2: Posting Engine Models
/// Version: 7.7.7 - Bank-Grade Ledger Posting Logic
/// 
/// Posting only allowed in ACTIVE state
/// All postings auditable with hash chaining
/// Supports currencies: EUR, USD, ZAR, CAD, GBP, AED, USDT, USDC, BTC, ETH, BNB, SOL
/// </summary>

public enum PostingType
{
    DEBIT,
    CREDIT
}

public enum PostingAdmissibility
{
    ADMISSIBLE,
    INSUFFICIENT_BALANCE,
    LIMIT_EXCEEDED,
    VAULT_LOCKED,
    COMPLIANCE_HOLD,
    EPOCH_MISMATCH,
    SIGNATURE_REQUIRED,
    ACTIVATION_REQUIRED,
    CURRENCY_MISMATCH,
    DUPLICATE_REFERENCE,
    REJECTED
}

public enum ReconciliationStatus
{
    BALANCED,
    UNBALANCED,
    PENDING_ENTRIES,
    RECONCILIATION_ERROR
}

/// <summary>
/// Supported currencies for posting operations
/// </summary>
public static class SupportedCurrencies
{
    public static readonly string[] All = { "EUR", "USD", "ZAR", "CAD", "GBP", "AED", "AUD", "BDT", "CHF", "HKD", "IDR", "INR", "JPY", "MVR", "OMR", "PHP", "SZL", "UGX", "XCD", "CNY", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };

    public static bool IsSupported(string currency) =>
        All.Contains(currency.ToUpperInvariant());

    public static int GetDecimalPlaces(string currency) => currency.ToUpperInvariant() switch
    {
        "BTC" => 8,
        "ETH" => 18,
        "BNB" => 18,
        "SOL" => 9,
        "USDT" => 6,
        "USDC" => 6,
        _ => 2
    };
}

/// <summary>
/// Request to apply a posting entry
/// </summary>
public class PostingApplyRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public PostingType Type { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string PostedBy { get; set; } = string.Empty;
    public string Narrative { get; set; } = string.Empty;
    public string? CounterpartyVaultId { get; set; }
    public string? ExternalReference { get; set; }
    public string? CorrelationId { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}

/// <summary>
/// Response for posting operations
/// </summary>
public class PostingResponse
{
    public bool Success { get; set; }
    public string PostingId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public PostingType Type { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public PostingAdmissibility Admissibility { get; set; }
    public decimal BalanceBefore { get; set; }
    public decimal BalanceAfter { get; set; }
    public DateTime PostedAtUtc { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    public string AuditHash { get; set; } = string.Empty;
    public string? PreviousPostingHash { get; set; }
}

/// <summary>
/// Posting entry record
/// </summary>
public class PostingEntry
{
    public long Id { get; set; }
    public string PostingId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public PostingType Type { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public decimal BalanceBefore { get; set; }
    public decimal BalanceAfter { get; set; }
    public PostingAdmissibility Admissibility { get; set; }
    public DateTime PostedAtUtc { get; set; } = DateTime.UtcNow;
    public string PostedBy { get; set; } = string.Empty;
    public string Narrative { get; set; } = string.Empty;
    public string? CounterpartyVaultId { get; set; }
    public string? ExternalReference { get; set; }
    public string Hash { get; set; } = string.Empty;
    public string? PreviousPostingHash { get; set; }
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Balance snapshot for a vault
/// </summary>
public class BalanceSnapshot
{
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public decimal AvailableBalance { get; set; }
    public decimal PendingDebits { get; set; }
    public decimal PendingCredits { get; set; }
    public decimal TotalBalance { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime SnapshotAtUtc { get; set; } = DateTime.UtcNow;
    public string LastPostingId { get; set; } = string.Empty;
    public string LastPostingHash { get; set; } = string.Empty;
    public int PostingCount { get; set; }
}

/// <summary>
/// Balance reconciliation request
/// </summary>
public class ReconciliationRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public decimal ExpectedBalance { get; set; }
    public string Currency { get; set; } = "USD";
    public string ReconciledBy { get; set; } = string.Empty;
    public string? CorrelationId { get; set; }
}

/// <summary>
/// Balance reconciliation response
/// </summary>
public class ReconciliationResponse
{
    public bool Success { get; set; }
    public string ReconciliationId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public ReconciliationStatus Status { get; set; }
    public decimal ExpectedBalance { get; set; }
    public decimal ActualBalance { get; set; }
    public decimal Variance { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime ReconciledAtUtc { get; set; }
    public int TotalDebits { get; set; }
    public int TotalCredits { get; set; }
    public decimal TotalDebitAmount { get; set; }
    public decimal TotalCreditAmount { get; set; }
    public string? ErrorCode { get; set; }
    public string? ErrorMessage { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    public string AuditHash { get; set; } = string.Empty;
}

/// <summary>
/// Posting history query request
/// </summary>
public class PostingHistoryRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string? EpochId { get; set; }
    public DateTime? FromDate { get; set; }
    public DateTime? ToDate { get; set; }
    public PostingType? Type { get; set; }
    public int Limit { get; set; } = 100;
    public int Offset { get; set; } = 0;
}

/// <summary>
/// Posting history response
/// </summary>
public class PostingHistoryResponse
{
    public string VaultId { get; set; } = string.Empty;
    public List<PostingEntry> Entries { get; set; } = new();
    public int TotalCount { get; set; }
    public int ReturnedCount { get; set; }
    public bool HasMore { get; set; }
}

/// <summary>
/// Admissibility check request
/// </summary>
public class AdmissibilityCheckRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public PostingType Type { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
}

/// <summary>
/// Admissibility check response
/// </summary>
public class AdmissibilityCheckResponse
{
    public bool IsAdmissible { get; set; }
    public PostingAdmissibility Admissibility { get; set; }
    public string VaultId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public PostingType Type { get; set; }
    public decimal RequestedAmount { get; set; }
    public decimal AvailableBalance { get; set; }
    public string Currency { get; set; } = "USD";
    public string? RejectionReason { get; set; }
    public DateTime CheckedAtUtc { get; set; } = DateTime.UtcNow;
}
