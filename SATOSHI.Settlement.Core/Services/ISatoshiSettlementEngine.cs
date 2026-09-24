using SATOSHI.Settlement.Core.Domain;
using SATOSHI.Settlement.Core.Enums;

namespace SATOSHI.Settlement.Core.Services;

// ══════════════════════════════════════════════════════════════════════════════
// S.A.T.O.S.H.I. SETTLEMENT ENGINE INTERFACE
//
// What it does:
//   ISatoshiSettlementEngine drives the settlement lifecycle for sovereign-grade
//   transactions in the KoreNation network:
//     1. Authorize transactions (multi-sig where required)
//     2. Submit to clearing network
//     3. Advance through CLEARING → CLEARED → SETTLING → SETTLED
//     4. Seal with KoreChain anchor (FINAL state — irreversible)
//
// Key invariants:
//   - All methods are idempotent for the same IdempotencyKey.
//   - FINAL state is irreversible. No exceptions. No workarounds.
//   - Amounts are never auto-corrected. Discrepancies fail with an explicit error.
//   - KoreChain anchor is required before FINAL transition.
//   - Every transition emits IAuditTrail event.
//   - CorrelationId threads through all events for end-to-end traceability.
// ══════════════════════════════════════════════════════════════════════════════

/// <summary>Request to create a new settlement transaction.</summary>
public sealed record CreateSettlementRequest(
    string IdempotencyKey,
    string CorrelationId,
    decimal Amount,
    string Currency,
    DateOnly ValueDate,
    string InstructingKoreId,
    string DebtorKoreId,
    string CreditorKoreId,
    SatoshiTransactionType TransactionType,
    IReadOnlyList<string>? IntermediaryKoreIds = null,
    string? LedgerEntryRef = null,
    string? SwiftMxRef = null,
    IReadOnlyDictionary<string, string>? Metadata = null
);

/// <summary>Request to authorize a transaction (move from CREATED → AUTHORIZED).</summary>
public sealed record AuthorizeSettlementRequest(
    string TransactionId,
    string IdempotencyKey,
    string CorrelationId,
    string AuthorizingKoreId,
    /// <summary>LICK signature over (TransactionId|Amount|Currency|CorrelationId).</summary>
    string LickSignature
);

/// <summary>Request to submit a transaction to clearing (AUTHORIZED → PENDING_CLEARING).</summary>
public sealed record SubmitClearingRequest(
    string TransactionId,
    string IdempotencyKey,
    string CorrelationId,
    string SubmittingKoreId,
    string ClearingNetworkRef
);

/// <summary>Request to confirm clearing completion (CLEARING → CLEARED).</summary>
public sealed record ConfirmClearingRequest(
    string TransactionId,
    string IdempotencyKey,
    string CorrelationId,
    string ConfirmingKoreId,
    string ClearingConfirmationRef
);

/// <summary>Request to initiate settlement (CLEARED → PENDING_SETTLEMENT).</summary>
public sealed record InitiateSettlementRequest(
    string TransactionId,
    string IdempotencyKey,
    string CorrelationId,
    string SettlementKoreId,
    string SettlementNetworkRef
);

/// <summary>Request to complete settlement and seal to FINAL (SETTLED → FINAL).</summary>
public sealed record SealFinalRequest(
    string TransactionId,
    string IdempotencyKey,
    string CorrelationId,
    string SealingKoreId,
    /// <summary>
    /// KoreChain TxId confirming the anchor. Required. FINAL cannot be applied without this.
    /// </summary>
    string KoreChainTxId
);

/// <summary>Request to void a transaction (CREATED or AUTHORIZED only).</summary>
public sealed record VoidTransactionRequest(
    string TransactionId,
    string IdempotencyKey,
    string CorrelationId,
    string RequestingKoreId,
    string VoidReason
);

/// <summary>Result of any settlement engine operation.</summary>
public sealed record SettlementOperationResult(
    bool Success,
    string CorrelationId,
    string? TransactionId,
    SatoshiTransactionState? NewState,
    string? ErrorCode,
    string? ErrorMessage,
    IReadOnlyDictionary<string, string>? Details = null
);

/// <summary>
/// The S.A.T.O.S.H.I. (Settlement And Transaction Of Sovereign Holdings In-real-time) engine.
/// All methods are idempotent for the same IdempotencyKey.
/// All state transitions are validated, audited, and anchored to KoreChain (at FINAL).
/// </summary>
public interface ISatoshiSettlementEngine
{
    /// <summary>
    /// Creates a new settlement transaction.
    /// Idempotent: same IdempotencyKey returns the same TransactionId without re-creating.
    /// </summary>
    Task<SettlementOperationResult> CreateAsync(CreateSettlementRequest request, CancellationToken ct = default);

    /// <summary>Authorizes the transaction (CREATED → AUTHORIZED). Requires LICK signature.</summary>
    Task<SettlementOperationResult> AuthorizeAsync(AuthorizeSettlementRequest request, CancellationToken ct = default);

    /// <summary>Submits to clearing network (AUTHORIZED → PENDING_CLEARING).</summary>
    Task<SettlementOperationResult> SubmitClearingAsync(SubmitClearingRequest request, CancellationToken ct = default);

    /// <summary>Confirms clearing is complete (CLEARING → CLEARED).</summary>
    Task<SettlementOperationResult> ConfirmClearingAsync(ConfirmClearingRequest request, CancellationToken ct = default);

    /// <summary>Initiates settlement (CLEARED → PENDING_SETTLEMENT).</summary>
    Task<SettlementOperationResult> InitiateSettlementAsync(InitiateSettlementRequest request, CancellationToken ct = default);

    /// <summary>
    /// Seals the transaction to FINAL. Irreversible.
    /// Requires KoreChain TxId. Transition SETTLED → FINAL.
    /// </summary>
    Task<SettlementOperationResult> SealFinalAsync(SealFinalRequest request, CancellationToken ct = default);

    /// <summary>
    /// Voids a transaction. Only permitted from CREATED or AUTHORIZED state.
    /// Idempotent: calling void on an already-voided transaction returns success.
    /// </summary>
    Task<SettlementOperationResult> VoidAsync(VoidTransactionRequest request, CancellationToken ct = default);

    /// <summary>Returns the current state of a transaction.</summary>
    Task<SatoshiSettlementTransaction?> GetTransactionAsync(string transactionId, CancellationToken ct = default);

    /// <summary>Returns the full settlement event history for a transaction.</summary>
    Task<IReadOnlyList<SatoshiSettlementEvent>> GetHistoryAsync(string transactionId, CancellationToken ct = default);

    /// <summary>Lists all transactions for a given KoreId (debtor or creditor).</summary>
    Task<IReadOnlyList<SatoshiSettlementTransaction>> ListByKoreIdAsync(string koreId, CancellationToken ct = default);
}
