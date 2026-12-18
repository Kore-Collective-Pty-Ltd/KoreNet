using System.Security.Cryptography;
using System.Text;
using SATOSHI.Settlement.Core.Enums;

namespace SATOSHI.Settlement.Core.Domain;

// ══════════════════════════════════════════════════════════════════════════════
// S.A.T.O.S.H.I. SETTLEMENT TRANSACTION
//
// Invariants:
//   - Amount is set at creation and NEVER modified. Any discrepancy fails the transition.
//   - Currency is ISO 4217. No auto-conversion.
//   - FINAL state is irreversible. Sealed by KoreChain TxId.
//   - TransactionId is deterministic: SHA-256 of (IdempotencyKey|Amount|Currency|CorrelationId).
//   - SettlementHistory is append-only.
//   - All monetary fields use decimal (not float/double).
//
// Threat assumptions:
//   - Adversarial replay: blocked by IdempotencyKey enforcement.
//   - Amount tampering: blocked by sealed TransactionId hash.
//   - State skipping: blocked by SatoshiSettlementStateMachine.AssertValidTransition.
// ══════════════════════════════════════════════════════════════════════════════

/// <summary>
/// Immutable record of a single state transition in a S.A.T.O.S.H.I. settlement transaction.
/// </summary>
public sealed record SatoshiSettlementEvent
{
    public required string EventId { get; init; }
    public required string TransactionId { get; init; }
    public required string CorrelationId { get; init; }
    public required SatoshiTransactionState PreviousState { get; init; }
    public required SatoshiTransactionState NextState { get; init; }
    public required SatoshiTransitionReason Reason { get; init; }
    public required string Description { get; init; }
    public required string AuthorizedByKoreId { get; init; }
    public required DateTimeOffset EventAtUtc { get; init; }
    public string? KoreChainTxId { get; init; }
    public bool IsAnchored { get; init; }
    public IReadOnlyDictionary<string, string> Metadata { get; init; } = new Dictionary<string, string>();
}

/// <summary>
/// A S.A.T.O.S.H.I. settlement transaction.
/// All amount fields use decimal with explicit 18-digit precision.
/// Currency is ISO 4217 (e.g., "USD", "EUR", "XKN" for KoreNation native).
/// </summary>
public sealed class SatoshiSettlementTransaction
{
    // ── Identity ─────────────────────────────────────────────────────────────

    /// <summary>
    /// Deterministic transaction ID: SHA-256(IdempotencyKey|Amount|Currency|CorrelationId).
    /// Computed at creation; never mutated.
    /// </summary>
    public string TransactionId { get; }

    /// <summary>Idempotency key: exactly-once delivery guarantee.</summary>
    public string IdempotencyKey { get; }

    /// <summary>Correlation ID from the originating request.</summary>
    public string CorrelationId { get; }

    /// <summary>UETR: Unique End-to-end Transaction Reference (ISO 20022).</summary>
    public string Uetr { get; }

    // ── Monetary ─────────────────────────────────────────────────────────────

    /// <summary>
    /// Settlement amount. Immutable after creation.
    /// MUST NOT be auto-corrected under any circumstance.
    /// Any discrepancy between expected and actual amount fails the transition with an explicit error.
    /// </summary>
    public decimal Amount { get; }

    /// <summary>ISO 4217 currency code. Immutable after creation.</summary>
    public string Currency { get; }

    /// <summary>Value date: the business date on which settlement shall occur.</summary>
    public DateOnly ValueDate { get; }

    // ── Participants ──────────────────────────────────────────────────────────

    /// <summary>KoreId of the instructing participant (originator of the settlement).</summary>
    public string InstructingKoreId { get; }

    /// <summary>KoreId of the debtor participant.</summary>
    public string DebtorKoreId { get; }

    /// <summary>KoreId of the creditor participant.</summary>
    public string CreditorKoreId { get; }

    /// <summary>KoreId(s) of any intermediary participants in the settlement chain.</summary>
    public IReadOnlyList<string> IntermediaryKoreIds { get; }

    // ── Classification ────────────────────────────────────────────────────────

    public SatoshiTransactionType TransactionType { get; }

    // ── State ────────────────────────────────────────────────────────────────

    /// <summary>Current state. Advances strictly forward (no backward transitions).</summary>
    public SatoshiTransactionState CurrentState { get; private set; } = SatoshiTransactionState.CREATED;

    /// <summary>KoreChain transaction ID. Set when the transaction is sealed to FINAL. Immutable once set.</summary>
    public string? KoreChainSealTxId { get; private set; }

    // ── History ───────────────────────────────────────────────────────────────

    private readonly List<SatoshiSettlementEvent> _history = new();
    public IReadOnlyList<SatoshiSettlementEvent> History => _history.AsReadOnly();

    // ── Timestamps ────────────────────────────────────────────────────────────

    public DateTimeOffset CreatedAtUtc { get; }
    public DateTimeOffset? FinalizedAtUtc { get; private set; }

    // ── Metadata ──────────────────────────────────────────────────────────────

    /// <summary>Optional reference to the originating ledger entry (KoreNet.Ledger.Core).</summary>
    public string? LedgerEntryRef { get; }

    /// <summary>Optional SWIFT MX message reference.</summary>
    public string? SwiftMxRef { get; }

    // ── Constructor ───────────────────────────────────────────────────────────

    public SatoshiSettlementTransaction(
        string idempotencyKey,
        string correlationId,
        decimal amount,
        string currency,
        DateOnly valueDate,
        string instructingKoreId,
        string debtorKoreId,
        string creditorKoreId,
        SatoshiTransactionType transactionType,
        IReadOnlyList<string>? intermediaryKoreIds = null,
        string? ledgerEntryRef = null,
        string? swiftMxRef = null)
    {
        // Validate all required inputs at creation — fail loudly, never silently correct.
        ArgumentException.ThrowIfNullOrWhiteSpace(idempotencyKey, nameof(idempotencyKey));
        ArgumentException.ThrowIfNullOrWhiteSpace(correlationId, nameof(correlationId));
        ArgumentException.ThrowIfNullOrWhiteSpace(currency, nameof(currency));
        ArgumentException.ThrowIfNullOrWhiteSpace(instructingKoreId, nameof(instructingKoreId));
        ArgumentException.ThrowIfNullOrWhiteSpace(debtorKoreId, nameof(debtorKoreId));
        ArgumentException.ThrowIfNullOrWhiteSpace(creditorKoreId, nameof(creditorKoreId));

        if (amount <= 0m)
            throw new ArgumentOutOfRangeException(nameof(amount),
                $"Settlement amount must be positive. Got: {amount}. Amount is NEVER auto-corrected.");

        if (currency.Length != 3)
            throw new ArgumentException($"Currency must be a 3-character ISO 4217 code. Got: '{currency}'.", nameof(currency));

        if (debtorKoreId == creditorKoreId)
            throw new ArgumentException("Debtor and creditor cannot be the same participant.", nameof(creditorKoreId));

        IdempotencyKey = idempotencyKey;
        CorrelationId = correlationId;
        Amount = amount;
        Currency = currency.ToUpperInvariant();
        ValueDate = valueDate;
        InstructingKoreId = instructingKoreId;
        DebtorKoreId = debtorKoreId;
        CreditorKoreId = creditorKoreId;
        TransactionType = transactionType;
        IntermediaryKoreIds = intermediaryKoreIds ?? Array.Empty<string>();
        LedgerEntryRef = ledgerEntryRef;
        SwiftMxRef = swiftMxRef;
        CreatedAtUtc = DateTimeOffset.UtcNow;
        Uetr = $"UETR-{Guid.NewGuid():N}".ToUpperInvariant();

        // Deterministic ID: any tampering with the key fields yields a different ID
        TransactionId = ComputeTransactionId(idempotencyKey, amount, currency, correlationId);

        // Emit creation event
        RecordEvent(new SatoshiSettlementEvent
        {
            EventId = $"EVT-{ComputeHash($"{TransactionId}|CREATED")[..12].ToUpperInvariant()}",
            TransactionId = TransactionId,
            CorrelationId = correlationId,
            PreviousState = SatoshiTransactionState.CREATED,
            NextState = SatoshiTransactionState.CREATED,
            Reason = SatoshiTransitionReason.SYSTEM_CREATED,
            Description = $"Transaction created. Amount={amount} {currency} ValueDate={valueDate:yyyy-MM-dd}.",
            AuthorizedByKoreId = instructingKoreId,
            EventAtUtc = CreatedAtUtc
        });
    }

    // ── State machine ─────────────────────────────────────────────────────────

    /// <summary>
    /// Applies a state transition. Validates the transition, records the event.
    /// Throws <see cref="InvalidOperationException"/> on invalid transitions.
    /// </summary>
    public void ApplyTransition(
        SatoshiTransactionState nextState,
        SatoshiTransitionReason reason,
        string authorizedByKoreId,
        string correlationId,
        string description,
        string? koreChainTxId = null,
        IReadOnlyDictionary<string, string>? metadata = null)
    {
        // FINAL is terminal — nothing may follow
        if (CurrentState == SatoshiTransactionState.FINAL)
            throw new InvalidOperationException(
                $"Transaction {TransactionId} is FINAL. No further transitions are permitted.");

        SatoshiSettlementStateMachine.AssertValidTransition(CurrentState, nextState);

        var evt = new SatoshiSettlementEvent
        {
            EventId = $"EVT-{ComputeHash($"{TransactionId}|{(int)CurrentState}|{(int)nextState}|{correlationId}")[..12].ToUpperInvariant()}",
            TransactionId = TransactionId,
            CorrelationId = correlationId,
            PreviousState = CurrentState,
            NextState = nextState,
            Reason = reason,
            Description = description,
            AuthorizedByKoreId = authorizedByKoreId,
            EventAtUtc = DateTimeOffset.UtcNow,
            KoreChainTxId = koreChainTxId,
            IsAnchored = koreChainTxId is not null,
            Metadata = metadata ?? new Dictionary<string, string>()
        };

        if (nextState == SatoshiTransactionState.FINAL)
        {
            if (koreChainTxId is null)
                throw new InvalidOperationException(
                    "Cannot transition to FINAL without a KoreChain TxId. The final seal requires KoreChain anchoring.");
            KoreChainSealTxId = koreChainTxId;
            FinalizedAtUtc = evt.EventAtUtc;
        }

        CurrentState = nextState;
        RecordEvent(evt);
    }

    /// <summary>Whether this transaction can still be voided (CREATED or AUTHORIZED only).</summary>
    public bool IsVoidable =>
        CurrentState == SatoshiTransactionState.CREATED ||
        CurrentState == SatoshiTransactionState.AUTHORIZED;

    /// <summary>Whether this transaction has reached a terminal state.</summary>
    public bool IsTerminal =>
        CurrentState == SatoshiTransactionState.FINAL ||
        CurrentState == SatoshiTransactionState.REJECTED ||
        CurrentState == SatoshiTransactionState.VOIDED;

    // ── Private ───────────────────────────────────────────────────────────────

    private void RecordEvent(SatoshiSettlementEvent evt) => _history.Add(evt);

    private static string ComputeTransactionId(string idempotencyKey, decimal amount, string currency, string correlationId)
    {
        // Amount formatted with 18 decimal places for tamper-evidence
        var raw = $"{idempotencyKey}|{amount:F18}|{currency.ToUpperInvariant()}|{correlationId}";
        return $"STX-{ComputeHash(raw)[..24].ToUpperInvariant()}";
    }

    private static string ComputeHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    // ── Persistence restore ───────────────────────────────────────────────────

    /// <summary>
    /// Restores a <see cref="SatoshiSettlementTransaction"/> from persisted state (e.g., EF Core).
    /// Does NOT emit a creation event. All events must be supplied via <paramref name="history"/>.
    /// </summary>
    public static SatoshiSettlementTransaction Restore(
        string transactionId,
        string idempotencyKey,
        string correlationId,
        string uetr,
        decimal amount,
        string currency,
        DateOnly valueDate,
        string instructingKoreId,
        string debtorKoreId,
        string creditorKoreId,
        SatoshiTransactionType transactionType,
        IReadOnlyList<string> intermediaryKoreIds,
        SatoshiTransactionState currentState,
        string? koreChainSealTxId,
        string? ledgerEntryRef,
        string? swiftMxRef,
        DateTimeOffset createdAtUtc,
        DateTimeOffset? finalizedAtUtc,
        IEnumerable<SatoshiSettlementEvent> history)
    {
        var tx = new SatoshiSettlementTransaction(
            transactionId, idempotencyKey, correlationId, uetr, amount, currency, valueDate,
            instructingKoreId, debtorKoreId, creditorKoreId, transactionType,
            intermediaryKoreIds, koreChainSealTxId, ledgerEntryRef, swiftMxRef,
            createdAtUtc, finalizedAtUtc, currentState, history);
        return tx;
    }

    // Private restore constructor — does NOT emit events, does NOT recompute TransactionId
    private SatoshiSettlementTransaction(
        string transactionId,
        string idempotencyKey,
        string correlationId,
        string uetr,
        decimal amount,
        string currency,
        DateOnly valueDate,
        string instructingKoreId,
        string debtorKoreId,
        string creditorKoreId,
        SatoshiTransactionType transactionType,
        IReadOnlyList<string> intermediaryKoreIds,
        string? koreChainSealTxId,
        string? ledgerEntryRef,
        string? swiftMxRef,
        DateTimeOffset createdAtUtc,
        DateTimeOffset? finalizedAtUtc,
        SatoshiTransactionState currentState,
        IEnumerable<SatoshiSettlementEvent> history)
    {
        TransactionId = transactionId;
        IdempotencyKey = idempotencyKey;
        CorrelationId = correlationId;
        Uetr = uetr;
        Amount = amount;
        Currency = currency;
        ValueDate = valueDate;
        InstructingKoreId = instructingKoreId;
        DebtorKoreId = debtorKoreId;
        CreditorKoreId = creditorKoreId;
        TransactionType = transactionType;
        IntermediaryKoreIds = intermediaryKoreIds;
        KoreChainSealTxId = koreChainSealTxId;
        LedgerEntryRef = ledgerEntryRef;
        SwiftMxRef = swiftMxRef;
        CreatedAtUtc = createdAtUtc;
        FinalizedAtUtc = finalizedAtUtc;
        CurrentState = currentState;
        _history.AddRange(history);
    }
}

/// <summary>
/// Pure state machine for S.A.T.O.S.H.I. settlement transitions.
/// </summary>
public static class SatoshiSettlementStateMachine
{
    private static readonly IReadOnlyDictionary<SatoshiTransactionState, IReadOnlySet<SatoshiTransactionState>> Transitions =
        new Dictionary<SatoshiTransactionState, IReadOnlySet<SatoshiTransactionState>>
        {
            [SatoshiTransactionState.CREATED]            = S(SatoshiTransactionState.AUTHORIZED, SatoshiTransactionState.VOIDED, SatoshiTransactionState.REJECTED),
            [SatoshiTransactionState.AUTHORIZED]         = S(SatoshiTransactionState.PENDING_CLEARING, SatoshiTransactionState.VOIDED, SatoshiTransactionState.REJECTED),
            [SatoshiTransactionState.PENDING_CLEARING]   = S(SatoshiTransactionState.CLEARING, SatoshiTransactionState.CLEARING_FAILED, SatoshiTransactionState.REJECTED),
            [SatoshiTransactionState.CLEARING]           = S(SatoshiTransactionState.CLEARED, SatoshiTransactionState.CLEARING_FAILED, SatoshiTransactionState.REJECTED),
            [SatoshiTransactionState.CLEARING_FAILED]    = S(SatoshiTransactionState.PENDING_CLEARING, SatoshiTransactionState.REJECTED), // retry or reject
            [SatoshiTransactionState.CLEARED]            = S(SatoshiTransactionState.PENDING_SETTLEMENT, SatoshiTransactionState.REJECTED),
            [SatoshiTransactionState.PENDING_SETTLEMENT] = S(SatoshiTransactionState.SETTLING, SatoshiTransactionState.SETTLEMENT_FAILED, SatoshiTransactionState.REJECTED),
            [SatoshiTransactionState.SETTLING]           = S(SatoshiTransactionState.SETTLED, SatoshiTransactionState.SETTLEMENT_FAILED, SatoshiTransactionState.REJECTED),
            [SatoshiTransactionState.SETTLEMENT_FAILED]  = S(SatoshiTransactionState.PENDING_SETTLEMENT, SatoshiTransactionState.REJECTED), // retry or reject
            [SatoshiTransactionState.SETTLED]            = S(SatoshiTransactionState.FINAL),
            [SatoshiTransactionState.FINAL]              = new HashSet<SatoshiTransactionState>(), // terminal
            [SatoshiTransactionState.REJECTED]           = new HashSet<SatoshiTransactionState>(), // terminal
            [SatoshiTransactionState.VOIDED]             = new HashSet<SatoshiTransactionState>(), // terminal
        };

    private static IReadOnlySet<SatoshiTransactionState> S(params SatoshiTransactionState[] states) =>
        new HashSet<SatoshiTransactionState>(states);

    public static bool IsTransitionValid(SatoshiTransactionState from, SatoshiTransactionState to) =>
        Transitions.TryGetValue(from, out var allowed) && allowed.Contains(to);

    public static void AssertValidTransition(SatoshiTransactionState from, SatoshiTransactionState to)
    {
        if (!IsTransitionValid(from, to))
            throw new InvalidOperationException(
                $"S.A.T.O.S.H.I. state machine violation: {from} → {to} is not a valid transition.");
    }
}
