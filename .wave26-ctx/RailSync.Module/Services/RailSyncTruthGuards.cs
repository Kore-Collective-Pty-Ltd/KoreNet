using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace RailSync.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the RailSync payment-sync
/// boundary: reversal processing/recovery
/// (<see cref="ReversalService"/>), ledger-state progression
/// (<see cref="LedgerSyncService"/>) and UETR sync
/// (<see cref="UetrSyncService"/>).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/> (PaymentDedupe
///    semantics): reversal events and reversal creation dedupe on the
///    external event id / payment+type+trigger identity + instruction hash
///    — the same reversal can never be processed twice across retries,
///    concurrent callers, delayed callbacks or failover. The EF-backed
///    <see cref="IdempotencyService"/> remains the event-ingest dedupe for
///    raw external events; this guard is the payment-operation dedupe.
///    Ambiguous outcomes are marked indeterminate and block resubmission
///    until resolved with evidence.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: marking a
///    reversal RECOVERED and progressing a ledger to SETTLED are
///    settlement-state claims — each requires a durable internal-outcome
///    decision naming exactly one next authorised action. Absent,
///    conflicting or ambiguous authority fails closed.
///  - <see cref="InMemorySettlementEvidenceRegister"/> (FactLedger reads):
///    ledger and UETR sync results now surface the independent
///    settlement-evidence projection for the payment alongside local sync
///    state — sync never asserts settlement truth the fact ledger does
///    not record.
///
/// Not wired (documented, not vacuous):
///  - <see cref="InMemoryAtomicityGuard"/>: sync operations are
///    state-record updates, not multi-leg atomic payments.
///  - <see cref="BeneficiaryDestinationInvariant"/>: RailSync consumes
///    already-submitted external events; destination truth is owned by the
///    originating payment modules' evidence registers, which the FactLedger
///    reads surface.
/// </summary>
internal static class RailSyncTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of a canonical instruction/event.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// FactLedger read: project all independently recorded settlement
    /// evidence facts for a payment identity. Returns the projection —
    /// callers surface it; they must never upgrade it to a stronger claim.
    /// </summary>
    public static Task<PaymentOutcomeProjection> ProjectSettlementFactsAsync(
        string paymentId, CancellationToken ct)
        => EvidenceRegister.ProjectAsync(paymentId, ct);

    /// <summary>
    /// Durable internal-outcome decision + advancement check before a
    /// reversal may be marked RECOVERED. Returns the verdict — callers
    /// MUST fail closed when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeRecoveredClaimAsync(
        string reversalId,
        string recoveryEventRef,
        CancellationToken ct)
    {
        var scope = "RailSync.Reversal.Recovered";
        var action = "MARK_RECOVERY_CONFIRMED";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: reversalId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "RAILSYNC-RECOVERY-EVIDENCE" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: recoveryEventRef,
            Decider: "RailSync.Module.ReversalService",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(reversalId, scope, action, ct);
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before a
    /// ledger-state progression may set CoreLedgerState.SETTLED. Returns
    /// the verdict — callers MUST fail closed when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeSettledLedgerStateAsync(
        string koreId,
        string settlementEvidenceRef,
        CancellationToken ct)
    {
        var scope = "RailSync.Ledger.CoreLedgerSettled";
        var action = "SET_CORE_LEDGER_SETTLED";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: koreId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "RAILSYNC-SETTLEMENT-EVIDENCE" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: settlementEvidenceRef,
            Decider: "RailSync.Module.LedgerSyncService",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(koreId, scope, action, ct);
    }
}
