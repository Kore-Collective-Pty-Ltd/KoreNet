using Common.Fabric.SettlementTruth;

namespace KoreNet.TransactionGate;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the settlement release gate —
/// the final checkpoint before irreversible operations (bank payment
/// dispatch, blockchain broadcast, vault release, treasury transfer,
/// correspondent movement, external connector send, final settlement
/// adapter operations).
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before a release verdict of
///    Allow may advance the transaction toward irreversible execution.
///    Absent, conflicting or ambiguous authority fails closed — the gate
///    downgrades the verdict instead of releasing.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: the gate revalidates a
///    transaction context that carries no authenticated destination
///    baseline (no stored instruction-of-record to compare an actual
///    destination against).
///  - <see cref="InMemorySettlementEvidenceRegister"/>: the gate observes
///    governance layer verdicts, not rail/beneficiary evidence; it mints
///    no settlement facts.
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: the gate authorises
///    release; it does not execute the payment. Execution-level dedupe
///    belongs at the rail/executor, not at a re-runnable revalidation
///    checkpoint (a repeated Allow verdict for unchanged evidence is an
///    idempotent authorisation, not a second execution).
///  - <see cref="InMemoryAtomicityGuard"/>: release is a single-leg gate
///    decision, not a multi-leg atomic operation.
/// </summary>
internal static class TransactionGateTruthGuards
{
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Scope under which release-advancement decisions are recorded.</summary>
    public const string ReleaseScope = "SettlementRelease";

    /// <summary>The single next action a release decision authorises.</summary>
    public const string ReleaseAction = "RELEASE_SETTLEMENT";

    /// <summary>
    /// Record the durable internal-outcome decision for a release and
    /// verify the workflow may advance. The decision names exactly one
    /// next authorised action; acceptance unlocks only that leg.
    /// Returns the verdict — callers MUST fail closed when
    /// <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeReleaseAsync(
        string transactionId,
        string correlationId,
        string evidenceRef,
        CancellationToken ct)
    {
        var paymentId = !string.IsNullOrWhiteSpace(transactionId) ? transactionId
            : !string.IsNullOrWhiteSpace(correlationId) ? correlationId
            : "UNKNOWN-TRANSACTION";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: ReleaseScope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "TRANSACTION-GATE" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "KoreNet.TransactionGate",
            NextAuthorisedAction: ReleaseAction), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(
            paymentId, ReleaseScope, ReleaseAction, ct);
    }

    /// <summary>
    /// Consume <see cref="PaymentTruthDecisionRecord.ReconciliationPermitted"/>:
    /// classify the release-scope decision history so callers can distinguish
    /// a reconcilable conflict (the false-brick pattern — release-review
    /// candidate) from a genuine authority conflict that stays closed.
    /// </summary>
    public static async Task<ReleaseReconciliationVerdict> ResolveReleaseReconciliationAsync(
        string transactionId,
        string correlationId,
        CancellationToken ct)
    {
        var paymentId = !string.IsNullOrWhiteSpace(transactionId) ? transactionId
            : !string.IsNullOrWhiteSpace(correlationId) ? correlationId
            : "UNKNOWN-TRANSACTION";
        return await ReleaseDecisionReconciliation.ResolveAsync(
            DecisionLedger, paymentId, ReleaseScope, ct);
    }
}
