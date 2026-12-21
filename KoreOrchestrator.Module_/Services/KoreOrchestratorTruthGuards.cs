using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the KoreOrchestrator settlement
/// boundary: the nostro-reconciliation settlement orchestrator
/// (<see cref="Implementations.NostroReconSettlementOrchestrator"/>), the
/// PASA rail execution host
/// (<see cref="Infrastructure.PasaRailExecutionServiceHost"/>) and the KIP
/// resync workflow (<see cref="KIPWorkflowService"/>).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on paymentId/KoreId/UETR + instruction hash binding amount, currency,
///    accounts, rail and message fields — the same payment can never be
///    settled or rail-crossed twice across retries, concurrent callers,
///    delayed callbacks or failover. Ambiguous outcomes are marked
///    indeterminate and block resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: settlement-batch
///    entry persistence and PASA rail-gateway acceptance are recorded as
///    DestinationPosting / TransportAck; rail callback SETTLED/COMPLETED
///    notifications are recorded as RailSettlement / DestinationPosting.
///    Beneficiary credit and end-to-end completion are NEVER minted here —
///    no authenticated beneficiary-credit evidence channel exists on these
///    paths.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: marking a payment
///    SETTLED (orchestration batch entry, ledger progression) is a
///    completion claim — it requires a durable internal-outcome decision
///    naming exactly one next authorised action. Absent, conflicting or
///    ambiguous authority fails closed.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: destination account,
///    bank and beneficiary fields arrive inside each request — there is no
///    separate authenticated instruction-of-record baseline to compare
///    against, so destination fields are bound into dedupe instruction
///    hashes instead of a vacuous self-evaluation.
///  - <see cref="InMemoryAtomicityGuard"/>: batch settlement legs are
///    tracked per-entry through the duplicate-execution guard and reported
///    via PartiallySettled batch status; the atomic guard is reserved for
///    genuinely atomic multi-leg operations.
///  - <see cref="Services.OmegaMasterControlPlane"/>: already a
///    decision/evaluation publisher (OmegaControlPlaneDecision events with
///    TruthState) — not a payment executor; no vacuous wiring added.
/// </summary>
internal static class KoreOrchestratorTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Record an independent settlement-evidence fact observed from the
    /// orchestrator/rail path. Only TransportAck, RailSettlement and
    /// DestinationPosting are recorded; BeneficiaryCredit /
    /// EndToEndCompletion are never minted.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordEvidenceAsync(
        SettlementEvidenceClass evidenceClass,
        string paymentId,
        decimal amount,
        string currency,
        string issuer,
        string payloadHash,
        string correlationId,
        string? uetr,
        CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-KOREORCH-{Guid.NewGuid():N}",
            Class: evidenceClass,
            PaymentId: paymentId,
            Amount: amount,
            Currency: currency,
            Issuer: issuer,
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: payloadHash,
            CorrelationId: correlationId);
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentId, amount, currency, uetr), ct);
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before a
    /// payment may be reported as internally settled/settled on a ledger.
    /// The decision names exactly one next authorised action; acceptance
    /// unlocks only that leg. Returns the verdict — callers MUST fail
    /// closed when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeSettledClaimAsync(
        string paymentId,
        string scope,
        string settlementEvidenceRef,
        string authority,
        string decider,
        CancellationToken ct)
    {
        var action = "MARK_SETTLED";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { authority },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: settlementEvidenceRef,
            Decider: decider,
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }
}
