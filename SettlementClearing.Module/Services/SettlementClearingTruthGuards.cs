using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace SettlementClearing.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the settlement-clearing money
/// paths — ExecuteSettlementAsync, ExecuteFlashSettlementAsync,
/// SubmitForClearingAsync and ReconcileSettlementAsync. Clearing IS
/// settlement: every batch/flash/clearing/reconcile outcome must carry
/// evidence facts and a durable internal-outcome decision before any
/// "Settled" status may be written.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on batch/flash/clearing id + instruction hash — the same
///    settlement can never execute twice across retries, concurrent
///    callers, delayed callbacks or failover. Ambiguous KoreChain
///    outcomes are marked indeterminate and block resubmission until
///    resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a KoreChain tx
///    hash is recorded as TransportAck; a rail-reported terminal settled
///    status is recorded as RailSettlement. DestinationPosting /
///    BeneficiaryCredit / EndToEndCompletion are NEVER minted here —
///    clearing has no authenticated beneficiary-credit channel, so the
///    credit leg stays outstanding (dual-fact partial outcome).
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before a batch/flash
///    outcome may be written as "Settled". Absent, conflicting or
///    ambiguous authority fails closed to the truthful "Submitted"
///    partial outcome.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: settlement batches
///    carry participant ids and accounts but no authenticated
///    instruction-of-record baseline; destination fields are bound into
///    the dedupe instruction hash instead.
///  - <see cref="InMemoryAtomicityGuard"/>: each call is a single
///    KoreChain submission, not a multi-leg atomic operation.
/// </summary>
internal static class SettlementClearingTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated settlement instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Begin a deduplicated settlement execution. Returns the gate result —
    /// callers MUST fail closed when <c>!Granted</c>.
    /// </summary>
    public static Task<ExecutionGateResult> TryBeginAsync(
        string settlementId, string operation, string instructionDetail, string executionId, CancellationToken ct)
        => DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(settlementId, InstructionHash($"sc|{operation}|{instructionDetail}|{settlementId}")),
            executionId, "SETTLEMENT-CLEARING", ct);

    /// <summary>
    /// Record KoreChain/rail evidence as an independent fact.
    /// TransportAck for chain acceptance; RailSettlement only when the rail
    /// itself reports a terminal settled status. DestinationPosting /
    /// BeneficiaryCredit / EndToEndCompletion are never minted here.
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
            FactId: $"FACT-SCLEAR-{Guid.NewGuid():N}",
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
    /// settlement outcome may be written as "Settled". The decision names
    /// exactly one next authorised action; acceptance unlocks only that
    /// leg. Returns the verdict — callers MUST fail closed (write the
    /// truthful partial outcome, never "Settled") when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeSettledWriteAsync(
        string settlementId,
        string scope,
        string evidenceRef,
        string actor,
        CancellationToken ct)
    {
        var action = "MARK_SETTLED";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: settlementId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallyFinalised,
            CandidateAuthorities: new[] { "SETTLEMENT-CLEARING" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: actor,
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(settlementId, scope, action, ct);
    }
}
