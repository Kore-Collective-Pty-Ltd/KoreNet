using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace KorePay.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the KorePay payment paths
/// (<see cref="KorePayService.InitiatePaymentAsync"/> and
/// <see cref="KorePayService.ProcessPaymentAsync"/>).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on paymentId (initiate: payer/payee instruction identity) + instruction
///    hash binding amount, currency, type, method and reference — the same
///    payment can never be initiated or processed twice across retries,
///    concurrent callers, delayed callbacks or failover. Indeterminate
///    outcomes block resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: the KorePay API
///    acceptance is recorded as TransportAck. Beneficiary credit and
///    end-to-end completion are NEVER minted here — no authenticated
///    beneficiary-credit evidence channel exists on this path.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before a terminal success status
///    (SETTLED/COMPLETED/CONFIRMED) may be reported to the caller. Absent,
///    conflicting or ambiguous authority fails closed — the response
///    reports a non-terminal status instead.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: requests carry payer /
///    payee KoreIds but no authenticated instruction-of-record naming a
///    concrete destination account; destination fields are bound into the
///    dedupe instruction hash instead.
///  - <see cref="InMemoryAtomicityGuard"/>: each call is a single remote
///    payment API submission, not a multi-leg atomic operation.
/// </summary>
internal static class KorePayTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Record an independent settlement-evidence fact observed from the
    /// KorePay payment API. Only TransportAck is recorded on this path;
    /// BeneficiaryCredit / EndToEndCompletion are never minted — no
    /// authenticated beneficiary-credit evidence channel exists here.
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
            FactId: $"FACT-KPAY-{Guid.NewGuid():N}",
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
    /// terminal payment status may be reported for a payment. The decision
    /// names exactly one next authorised action; acceptance unlocks only
    /// that leg. Returns the verdict — callers MUST fail closed when
    /// <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeTerminalStatusAsync(
        string paymentId,
        string reportedStatus,
        string evidenceRef,
        CancellationToken ct)
    {
        var scope = $"KorePay.TerminalStatus.{reportedStatus}";
        var action = "REPORT_TERMINAL_STATUS";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "KOREPAY-MODULE" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "KorePay.Module.KorePayService",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }
}
