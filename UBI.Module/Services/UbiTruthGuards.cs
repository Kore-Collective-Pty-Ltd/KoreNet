using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace UBI.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for UBI distribution cycles
/// (<see cref="UbiDistributionService.ExecuteCycleAsync"/>).
///
/// A distribution cycle fans out N per-recipient disbursements — a
/// multi-leg payment operation. Process-wide guard instances resolved
/// through <see cref="PaymentTruthStores"/>: durable JSONL backing when a
/// store directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: cycle-level dedupe on
///    cycleId + instruction hash binding nation, amount-per-recipient,
///    currency and cycle type — a cycle can never execute twice across
///    retries, concurrent callers, delayed callbacks or failover. On a
///    denied replay the already-recorded disbursements for that cycle are
///    returned (idempotent read-back), never re-created.
///  - <see cref="InMemoryAtomicityGuard"/>: each cycle registers an atomic
///    operation with one irreversible leg per recipient disbursement.
///    Leg transitions are persisted individually so a partial or
///    indeterminate outcome is always reconstructable; the cycle is only
///    marked COMPLETED when every leg is committed on evidence. A
///    beneficiary-credit or end-to-end claim is never minted.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: each
///    disbursement's terminal "DISBURSED" status requires a durable
///    internal-outcome decision naming exactly one next authorised action.
///    Absent, conflicting or ambiguous authority fails closed — the
///    disbursement stays PENDING and the cycle reports
///    PARTIALLY_DISBURSED, never COMPLETED.
///
/// Not wired (documented, not vacuous):
///  - <see cref="InMemorySettlementEvidenceRegister"/>: no rail submission
///    exists on this path — disbursements are internal ledger records, so
///    no TransportAck/RailSettlement fact can be truthfully recorded. The
///    decision ledger record is the disbursement's evidence anchor.
///  - <see cref="BeneficiaryDestinationInvariant"/>: the recipient wallet
///    address is bound into the leg identity; there is no separate
///    authenticated instruction-of-record baseline to compare against.
/// </summary>
internal static class UbiTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemoryAtomicityGuard AtomicityGuard = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated distribution instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Durable internal-outcome decision + advancement check before a
    /// disbursement may be reported as DISBURSED (internally settled on the
    /// UBI ledger). Returns the verdict — callers MUST fail closed when
    /// <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeDisbursedStatusAsync(
        string paymentRef,
        string cycleId,
        CancellationToken ct)
    {
        var scope = "UBI.Disbursement.Disbursed";
        var action = "MARK_DISBURSED";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentRef,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "UBI-MODULE-INTERNAL-LEDGER" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: $"UBI-CYCLE:{cycleId}",
            Decider: "UBI.Module.UbiDistributionService",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentRef, scope, action, ct);
    }
}
