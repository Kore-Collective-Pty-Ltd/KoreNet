using Common.Fabric.SettlementTruth;

namespace KoreNet.Ledger.Core.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the ledger promotion engine —
/// the Recognized → LegallyPending → Promoted → Settled → Immutable state
/// machine.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemorySettlementEvidenceRegister"/>: promotion
///    PROMOTED → SETTLED requires an independently recorded settlement
///    evidence fact (RailSettlement or DestinationPosting) for the
///    payment identity. An internal ledger state may never claim
///    "settled" on transport acks or bare assertions — absent evidence
///    fails closed and the entry stays PROMOTED.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before SETTLED and IMMUTABLE
///    may advance the workflow. Absent, conflicting or ambiguous
///    authority fails closed.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: ledger entries carry
///    source/target account ids but no authenticated destination
///    baseline naming the required beneficiary destination.
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: the promotion state
///    machine is itself idempotent — a second PromoteAsync on a SETTLED
///    entry cannot re-transition; payment-execution dedupe belongs at the
///    rail submitters upstream.
///  - <see cref="InMemoryAtomicityGuard"/>: promotion is a linear state
///    machine, not a multi-leg atomic operation.
/// </summary>
internal static class LedgerTruthGuards
{
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>
    /// Payment identity used for evidence/decision records: the entry's
    /// KoreId (canonical payment identity), falling back to UETR then the
    /// entry id so a fact is always attributable.
    /// </summary>
    public static string PaymentIdentityFor(string? koreId, string? uetr, Guid entryId)
        => !string.IsNullOrWhiteSpace(koreId) ? koreId
            : !string.IsNullOrWhiteSpace(uetr) ? uetr
            : entryId.ToString();

    /// <summary>
    /// Settlement promotion requires independently recorded settlement
    /// evidence: rail settlement or destination posting. Transport acks
    /// and beneficiary credit are neither necessary nor sufficient —
    /// internal ledger settlement is not beneficiary credit.
    /// </summary>
    public static async Task<bool> HasSettlementEvidenceAsync(
        string paymentId, CancellationToken ct = default)
    {
        var projection = await EvidenceRegister.ProjectAsync(paymentId, ct);
        return projection.RailSettled || projection.DestinationPosted;
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before an
    /// internal ledger outcome (SETTLED / IMMUTABLE) may advance the
    /// workflow. The decision names exactly one next authorised action;
    /// acceptance unlocks only that leg. Returns the verdict — callers
    /// MUST fail closed when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizePromotionAsync(
        string paymentId,
        string scope,
        string action,
        string evidenceRef,
        string promotedBy,
        CancellationToken ct)
    {
        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: scope.Contains("Immutable", StringComparison.OrdinalIgnoreCase)
                ? ProposedInternalOutcome.InternallyFinalised
                : ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "LEDGER-CORE-PROMOTION" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "KoreNet.Ledger.Core.PromotionEngine",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }
}
