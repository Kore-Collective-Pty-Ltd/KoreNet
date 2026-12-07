using Common.Fabric.SettlementTruth;

namespace PaymentFinality.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the payment-finality module's
/// parallel batch processor and RTN finality projection — the paths that
/// advance the payment_finalities state machine outside the already-wired
/// <see cref="PaymentFinalityService"/>.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemorySettlementEvidenceRegister"/>: RTN-observed
///    evidence is recorded as independent facts — TransportAck for
///    instruction acceptance, RailSettlement for posting/settlement
///    evidence, and BeneficiaryCredit ONLY for CREDIT_EVIDENCE that
///    <see cref="RtnEvidenceAuthority"/> found institution-authenticated
///    (verified credential bound to the issuing bank) and matched on the
///    instruction-of-record identity + amount + currency. A rejected credit
///    fact blocks the credit walk — fail closed.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before ECONOMICALLY_FINAL
///    may be recorded through either path. Absent, conflicting or
///    ambiguous authority fails closed.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: projection inputs
///    carry beneficiary account fields but no authenticated
///    instruction-of-record baseline; destination fields are bound into
///    evidence facts instead.
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: both paths are
///    idempotent by state rank / entity key — a second walk cannot
///    re-transition; payment-execution dedupe belongs at rail submitters.
///  - <see cref="InMemoryAtomicityGuard"/>: the finality chain is a
///    linear state machine, not a multi-leg atomic operation.
/// </summary>
internal static class FinalityTruthGuards
{
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>
    /// Record an independent settlement-evidence fact observed via the
    /// RTN (bank-agent) channel. Only classes this path can actually
    /// evidence are recorded; EndToEndCompletion is never minted here.
    /// Returns the acceptance result — callers MUST fail closed when
    /// <c>!Accepted</c> for credit-class facts.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordRtnEvidenceAsync(
        SettlementEvidenceClass evidenceClass,
        PaymentIdentity expected,
        decimal? evidenceAmount,
        string? evidenceCurrency,
        string issuer,
        string payloadHash,
        string correlationId,
        bool authenticated,
        CancellationToken ct)
    {
        // The fact carries what the evidence itself asserted; the expected
        // identity is the instruction of record. Keeping them separate is what
        // makes the register's amount/currency match meaningful.
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-RTN-{Guid.NewGuid():N}",
            Class: evidenceClass,
            PaymentId: expected.PaymentId,
            Amount: evidenceAmount,
            Currency: evidenceCurrency?.Trim().ToUpperInvariant(),
            Issuer: issuer,
            Authenticated: authenticated,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: payloadHash,
            CorrelationId: correlationId);
        return EvidenceRegister.RecordAsync(fact, expected with { Currency = expected.Currency.Trim().ToUpperInvariant() }, ct);
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before
    /// ECONOMICALLY_FINAL may be recorded. The decision names exactly one
    /// next authorised action; acceptance unlocks only that leg.
    /// Returns the verdict — callers MUST fail closed when
    /// <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeEconomicFinalityAsync(
        string paymentId,
        string evidenceRef,
        string authority,
        CancellationToken ct)
    {
        var scope = "PaymentFinality.EconomicFinality";
        var action = "RECORD_ECONOMICALLY_FINAL";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallyFinalised,
            CandidateAuthorities: new[] { authority },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: authority,
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }
}
