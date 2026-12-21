using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace KoreSettlement.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the real-time settlement
/// executor (<see cref="RealTimeSettlementService"/>) — the Fedwire /
/// SWIFT / SEPA / blockchain / default-rail dispatch behind
/// ProcessSettlementAsync.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on TransactionKoreId + instruction hash binding rail,
///    amount, source/destination accounts and reference — the same
///    settlement instruction can never be submitted twice across
///    retries, concurrent callers, delayed callbacks or failover.
///    Ambiguous transport outcomes are marked indeterminate and block
///    resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: rail acceptance
///    is recorded as TransportAck; a gateway-reported settled status is
///    recorded as RailSettlement. Beneficiary credit and end-to-end
///    completion are NEVER minted here — no authenticated
///    beneficiary-credit channel exists on these rails.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before a SETTLED status may
///    be reported to the caller. Absent, conflicting or ambiguous
///    authority fails closed — the response reports PROCESSING, not
///    SETTLED.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: settlement requests
///    carry source/destination account identifiers but no authenticated
///    instruction-of-record baseline; destination fields are bound into
///    the dedupe instruction hash instead.
///  - <see cref="InMemoryAtomicityGuard"/>: each settlement is a single
///    rail submission, not a multi-leg atomic operation.
/// </summary>
internal static class SettlementTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Record an independent settlement-evidence fact observed from a
    /// settlement rail gateway. Only TransportAck and RailSettlement are
    /// recorded on this path; BeneficiaryCredit / EndToEndCompletion are
    /// never minted — no authenticated beneficiary-credit evidence
    /// channel exists here.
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
            FactId: $"FACT-KS-{Guid.NewGuid():N}",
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
    /// Durable internal-outcome decision + advancement check before a
    /// SETTLED status may be reported for a payment. The decision names
    /// exactly one next authorised action; acceptance unlocks only that
    /// leg. Returns the verdict — callers MUST fail closed when
    /// <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeSettledClaimAsync(
        string paymentId,
        string evidenceRef,
        string rail,
        CancellationToken ct)
    {
        var scope = "RealTimeSettlement.SettledClaim";
        var action = "REPORT_SETTLED_STATUS";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { $"KORESETTLEMENT-{rail}" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "KoreSettlement.Module.RealTimeSettlementService",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }
}
