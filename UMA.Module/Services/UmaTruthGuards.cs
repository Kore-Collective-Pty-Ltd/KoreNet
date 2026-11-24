using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace UMA.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the UMA payment-execution
/// boundary (<see cref="UMAService.ExecutePaymentAsync"/> — fail-closed
/// stub — and the live fiat variant
/// <see cref="FiatUMAService.ExecuteFiatPaymentAsync"/> which shares the
/// same payment-execution contract via the Kore Orchestrator
/// vault-to-account rail).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on paymentId/paymentRequestId + UETR + instruction hash binding
///    sender, receiver, amount, currency, source vault and reference — the
///    same payment can never execute twice across retries, concurrent
///    callers, delayed callbacks or failover. Ambiguous outcomes are marked
///    indeterminate and block resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: orchestrator API
///    acceptance is recorded as TransportAck; a rail-reported completed
///    status is recorded as RailSettlement. Beneficiary credit and
///    end-to-end completion are NEVER minted here — no authenticated
///    beneficiary-credit evidence channel exists on this path.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before a terminal payment
///    status may be reported. Absent, conflicting or ambiguous authority
///    fails closed — the response reports a non-terminal status.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: the beneficiary
///    account is resolved from the receiver UMA at execution time and is
///    bound into the dedupe instruction hash; there is no separate
///    authenticated instruction-of-record baseline to compare against.
///  - <see cref="InMemoryAtomicityGuard"/>: each execution is a single
///    orchestrator transfer submission, not a multi-leg atomic operation.
/// </summary>
internal static class UmaTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Record an independent settlement-evidence fact observed from the
    /// payment rail. Only TransportAck and RailSettlement are recorded on
    /// this path; BeneficiaryCredit / EndToEndCompletion are never minted.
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
            FactId: $"FACT-UMA-{Guid.NewGuid():N}",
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
    /// terminal payment status may be reported. The decision names exactly
    /// one next authorised action; acceptance unlocks only that leg.
    /// Returns the verdict — callers MUST fail closed when
    /// <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeTerminalStatusAsync(
        string paymentId,
        string reportedStatus,
        string evidenceRef,
        string authority,
        CancellationToken ct)
    {
        var scope = $"UMA.Payment.{reportedStatus}";
        var action = "REPORT_TERMINAL_STATUS";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { authority },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "UMA.Module",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }
}
