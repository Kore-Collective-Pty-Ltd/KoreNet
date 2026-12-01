using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace Treasury.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the Treasury money-movement
/// paths (<see cref="TreasuryService.TransferToReserveAsync"/> and
/// <see cref="TreasuryCryptoService"/> payment-intent execution).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on the reserve-transfer instruction (source treasury + reserve type +
///    amount + currency + justification) and on the crypto payment intent
///    (correlation id / idempotency key + instruction hash) — the same
///    movement can never execute twice across retries, concurrent callers,
///    delayed callbacks or failover. Ambiguous outcomes are marked
///    indeterminate and block resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: downstream rail
///    evidence (Fedwire ack/settlement reported by the intent pipeline) is
///    recorded as independent facts. Beneficiary credit and end-to-end
///    completion are NEVER minted here — no authenticated
///    beneficiary-credit evidence channel exists on this path.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before an internal outcome
///    (e.g. intent reaching a terminal EXECUTED state) may advance the
///    workflow. Absent, conflicting or ambiguous authority fails closed.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: reserve transfers name
///    a reserve type, not a beneficiary destination account; crypto intents
///    carry a destination wallet bound into the dedupe instruction hash.
///  - <see cref="InMemoryAtomicityGuard"/>: each operation is a single
///    treasury movement, not a multi-leg atomic operation.
/// </summary>
internal static class TreasuryTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Record an independent settlement-evidence fact. Only classes this
    /// path can actually evidence are accepted downstream — rail ack /
    /// settlement observed from the intent pipeline. BeneficiaryCredit /
    /// EndToEndCompletion are never minted here.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordEvidenceAsync(
        SettlementEvidenceClass evidenceClass,
        string paymentId,
        decimal amount,
        string currency,
        string issuer,
        string payloadHash,
        string correlationId,
        CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-TRSY-{Guid.NewGuid():N}",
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
            fact, new PaymentIdentity(paymentId, amount, currency), ct);
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before an
    /// internal outcome may advance a treasury workflow. The decision names
    /// exactly one next authorised action; acceptance unlocks only that
    /// leg. Returns the verdict — callers MUST fail closed when
    /// <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeInternalOutcomeAsync(
        string paymentId,
        string scope,
        ProposedInternalOutcome outcome,
        string evidenceRef,
        string authority,
        string nextAction,
        CancellationToken ct)
    {
        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: outcome,
            CandidateAuthorities: new[] { authority },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "Treasury.Module",
            NextAuthorisedAction: nextAction), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, nextAction, ct);
    }
}
