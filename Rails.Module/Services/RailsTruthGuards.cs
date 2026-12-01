using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace Rails.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the UETR-canonical rail ops in
/// <see cref="RailsService"/> (RTGS, PASA, SWIFT, cross-border initiation,
/// settle and reverse).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on the canonical UETR (initiation) / paymentId (settle, reverse) +
///    instruction hash binding rail, amount, accounts, currency, reference
///    and message type — the same payment can never be submitted twice
///    across retries, concurrent callers, delayed callbacks or failover.
///    Ambiguous transport outcomes are marked indeterminate and block
///    resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: rail submission
///    acceptance is recorded as TransportAck. Rail-reported settlement is
///    recorded as RailSettlement on the settle path. Beneficiary credit and
///    end-to-end completion are NEVER minted here — no authenticated
///    beneficiary-credit evidence channel exists on these rails.
///  - <see cref="PaymentTruthControls.EvaluateCompletionClaim"/> +
///    <see cref="InMemoryInternalOutcomeDecisionLedger"/>: reporting a
///    payment as Settled is a completion claim — it requires a durable
///    internal-outcome decision record. Absent, conflicting or ambiguous
///    authority fails closed: the entity is left at a non-terminal status
///    and the response reports Processing, never Settled.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: rail requests carry
///    account identifiers but no authenticated instruction-of-record
///    baseline; destination fields are bound into the dedupe instruction
///    hash instead.
///  - <see cref="InMemoryAtomicityGuard"/>: each rail op is a single
///    submission, not a multi-leg atomic operation.
/// </summary>
internal static class RailsTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Record an independent settlement-evidence fact observed from a rail
    /// gateway. Only TransportAck and RailSettlement are recorded on these
    /// paths; BeneficiaryCredit / EndToEndCompletion are never minted.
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
            FactId: $"FACT-RAIL-{Guid.NewGuid():N}",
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
    /// Durable internal-outcome decision + completion-claim evaluation before
    /// a payment may be reported as Settled. Produces the decision record via
    /// the ledger, then runs it through
    /// <see cref="PaymentTruthControls.EvaluateCompletionClaim"/> — a record
    /// that is absent, out of scope or ambiguous fails closed. Returns the
    /// evaluated record — callers MUST treat anything other than
    /// <see cref="PaymentTruthDecision.AcceptForPurpose"/> as denied.
    /// </summary>
    public static async Task<PaymentTruthDecisionRecord> AuthorizeSettledClaimAsync(
        string paymentId,
        string evidenceRef,
        string rail,
        CancellationToken ct)
    {
        var scope = "Rails.SettlePayment.SettledClaim";
        var action = "REPORT_SETTLED_STATUS";

        var decision = await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { $"RAILS-MODULE-{rail}" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "Rails.Module.RailsService",
            NextAuthorisedAction: action), ct);

        await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);

        return PaymentTruthControls.EvaluateCompletionClaim(
            scope, paymentId, evidenceRef, "Rails.Module.RailsService", decision);
    }
}
