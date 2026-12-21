using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;

namespace CoreBanking.Connectors.Module.Abstractions;

/// <summary>
/// Universal interface for all core banking system connectors.
/// Every connector must implement account discovery, ledger queries,
/// transaction retrieval, posting status, and artifact retrieval.
/// All operations are LICK-signed and audit-anchored.
/// </summary>
public interface ICoreBankingConnector
{
    /// <summary>Unique identifier for this connector type</summary>
    string ConnectorId { get; }

    /// <summary>Display name of the core banking system</summary>
    string SystemName { get; }

    /// <summary>Connector version</summary>
    string Version { get; }

    /// <summary>Check connectivity and health of the core banking system</summary>
    Task<ConnectorHealthResult> CheckHealthAsync(CancellationToken ct = default);

    /// <summary>Discover all accounts accessible through this connector</summary>
    Task<AccountDiscoveryResult> DiscoverAccountsAsync(
        AccountDiscoveryRequest request, CancellationToken ct = default);

    /// <summary>Query the current ledger state for an account</summary>
    Task<LedgerStateResult> QueryLedgerStateAsync(
        LedgerStateRequest request, CancellationToken ct = default);

    /// <summary>Retrieve transactions for an account within a time window</summary>
    Task<TransactionRetrievalResult> RetrieveTransactionsAsync(
        TransactionRetrievalRequest request, CancellationToken ct = default);

    /// <summary>Query the posting status for a specific transaction</summary>
    Task<PostingStatusResult> QueryPostingStatusAsync(
        PostingStatusRequest request, CancellationToken ct = default);

    /// <summary>Retrieve artifacts (statements, confirmations, slips) for a transaction</summary>
    Task<ArtifactRetrievalResult> RetrieveArtifactsAsync(
        ArtifactRetrievalRequest request, CancellationToken ct = default);

    /// <summary>Execute a posting instruction against the core banking system</summary>
    Task<PostingExecutionResult> ExecutePostingAsync(
        PostingExecutionRequest request, CancellationToken ct = default);

    /// <summary>Query nostro account balance and movements</summary>
    Task<NostroQueryResult> QueryNostroAsync(
        NostroQueryRequest request, CancellationToken ct = default);
}

// ──────────────────────────────────────────────────
// Health
// ──────────────────────────────────────────────────
public record ConnectorHealthResult(
    bool IsHealthy,
    string ConnectorId,
    string SystemName,
    string Version,
    DateTime Timestamp,
    string? ErrorMessage = null,
    Dictionary<string, object>? Diagnostics = null);

// ──────────────────────────────────────────────────
// Account Discovery
// ──────────────────────────────────────────────────
public record AccountDiscoveryRequest(
    string InstitutionId,
    string? BranchCode = null,
    string? AccountType = null,
    string? Currency = null,
    int MaxResults = 1000);

public record AccountDiscoveryResult(
    bool Success,
    List<DiscoveredAccount> Accounts,
    int TotalCount,
    string? ContinuationToken = null,
    string? ErrorMessage = null);

public record DiscoveredAccount(
    string AccountId,
    string AccountNumber,
    string AccountType,
    string Currency,
    string? BranchCode,
    string? AccountName,
    string? BicSwift,
    string? Iban,
    decimal? AvailableBalance,
    decimal? BookBalance,
    DateTime? LastActivityDate,
    string Status,
    Dictionary<string, object>? Metadata = null);

// ──────────────────────────────────────────────────
// Ledger State
// ──────────────────────────────────────────────────
public record LedgerStateRequest(
    string AccountId,
    string? Currency = null,
    DateTime? AsOfDate = null);

public record LedgerStateResult(
    bool Success,
    string AccountId,
    decimal BookBalance,
    decimal AvailableBalance,
    decimal? PendingCredits,
    decimal? PendingDebits,
    string Currency,
    DateTime AsOfDate,
    DateTime LastUpdated,
    string? ErrorMessage = null,
    Dictionary<string, object>? Metadata = null);

// ──────────────────────────────────────────────────
// Transaction Retrieval
// ──────────────────────────────────────────────────
public record TransactionRetrievalRequest(
    string AccountId,
    DateTime FromDate,
    DateTime ToDate,
    string? Currency = null,
    string? TransactionType = null,
    decimal? MinAmount = null,
    decimal? MaxAmount = null,
    string? Reference = null,
    int MaxResults = 5000,
    string? ContinuationToken = null);

public record TransactionRetrievalResult(
    bool Success,
    List<CoreBankingTransaction> Transactions,
    int TotalCount,
    string? ContinuationToken = null,
    string? ErrorMessage = null);

public record CoreBankingTransaction(
    string TransactionId,
    string AccountId,
    string TransactionType,
    decimal Amount,
    string Currency,
    DateTime ValueDate,
    DateTime BookingDate,
    string? Reference,
    string? CounterpartyAccount,
    string? CounterpartyName,
    string? CounterpartyBic,
    string? RemittanceInfo,
    string? Uetr,
    string PostingStatus,
    string? NarrativeText,
    Dictionary<string, object>? Metadata = null);

// ──────────────────────────────────────────────────
// Posting Status
// ──────────────────────────────────────────────────
public record PostingStatusRequest(
    string TransactionId,
    string? AccountId = null,
    string? Reference = null,
    string? Uetr = null);

public record PostingStatusResult(
    bool Success,
    string TransactionId,
    string PostingState,
    DateTime? PostedAt,
    DateTime? ValueDate,
    decimal? PostedAmount,
    string? Currency,
    string? RejectReason,
    string? ErrorMessage = null,
    Dictionary<string, object>? Metadata = null);

public static class PostingStates
{
    public const string PENDING = "PENDING";
    public const string POSTED = "POSTED";
    public const string REJECTED = "REJECTED";
    public const string REVERSED = "REVERSED";
    public const string HELD = "HELD";
    public const string SUSPENSE = "SUSPENSE";
    public const string UNKNOWN = "UNKNOWN";
}

// ──────────────────────────────────────────────────
// Artifact Retrieval
// ──────────────────────────────────────────────────
public record ArtifactRetrievalRequest(
    string TransactionId,
    string? ArtifactType = null,
    string? AccountId = null);

public record ArtifactRetrievalResult(
    bool Success,
    List<BankingArtifact> Artifacts,
    string? ErrorMessage = null);

public record BankingArtifact(
    string ArtifactId,
    string ArtifactType,
    string TransactionId,
    string? ContentType,
    byte[]? Content,
    string? ContentUrl,
    DateTime RetrievedAt,
    Dictionary<string, object>? Metadata = null);

public static class ArtifactTypes
{
    public const string BANK_SLIP = "BANK_SLIP";
    public const string MT103_CONFIRMATION = "MT103_CONFIRMATION";
    public const string MT910_CONFIRMATION = "MT910_CONFIRMATION";
    public const string SETTLEMENT_CONFIRMATION = "SETTLEMENT_CONFIRMATION";
    public const string NOSTRO_STATEMENT = "NOSTRO_STATEMENT";
    public const string DEBIT_ADVICE = "DEBIT_ADVICE";
    public const string CREDIT_ADVICE = "CREDIT_ADVICE";
    public const string ACCOUNT_STATEMENT = "ACCOUNT_STATEMENT";
}

// ──────────────────────────────────────────────────
// Posting Execution
// ──────────────────────────────────────────────────
public record PostingExecutionRequest(
    string AccountId,
    decimal Amount,
    string Currency,
    string PostingType,
    DateTime ValueDate,
    string Reference,
    string? CounterpartyAccount,
    string? CounterpartyName,
    string? RemittanceInfo,
    string? BookingInstructionId,
    string? Uetr,
    string AuthorizedBy,
    string? LickSignature = null,
    long? LickTimestamp = null,
    // Payment identity binding (W6-COREBANKING-ID). All optional so existing
    // human-operated callers keep working; when absent the connector derives a
    // deterministic identity from the instruction itself.
    //   PaymentId       — upstream payment/instruction id used to correlate the
    //                     posting back to the payment instruction (falls back to
    //                     Uetr, then BookingInstructionId, then Reference).
    //   InstructionHash — caller-supplied canonical instruction hash; when
    //                     omitted the connector computes one over the posting
    //                     payload. A supplied hash that conflicts with the bound
    //                     payment id fails closed.
    //   ExecutionId     — caller idempotency key for this execution attempt.
    string? PaymentId = null,
    string? InstructionHash = null,
    string? ExecutionId = null);

public record PostingExecutionResult(
    bool Success,
    string? TransactionId,
    string PostingState,
    DateTime? PostedAt,
    string? ErrorMessage = null,
    string? RejectReason = null);

// ──────────────────────────────────────────────────
// Nostro Query
// ──────────────────────────────────────────────────
public record NostroQueryRequest(
    string NostroAccountId,
    DateTime? AsOfDate = null,
    string? Currency = null);

public record NostroQueryResult(
    bool Success,
    string NostroAccountId,
    decimal OpeningBalance,
    decimal ClosingBalance,
    decimal? PendingCredits,
    decimal? PendingDebits,
    string Currency,
    DateTime AsOfDate,
    List<NostroMovement>? Movements = null,
    string? ErrorMessage = null);

public record NostroMovement(
    string MovementId,
    decimal Amount,
    string Direction,
    DateTime ValueDate,
    string? Reference,
    string? CounterpartyBic,
    string? Narrative);
