using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace SovereignEscrow.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the sovereign escrow money
/// paths — ReleaseEscrowAsync, SettleEscrowAsync and RefundEscrowAsync,
/// which execute escrow release / settlement / refund on KoreChain and
/// advance the escrow state in Fabric.Data.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on escrow id + instruction hash binding operation, rail and
///    destination — the same release/settle/refund can never execute
///    twice across retries, concurrent callers, delayed callbacks or
///    failover. Ambiguous chain outcomes are marked indeterminate and
///    block resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a KoreChain
///    transaction hash is recorded as TransportAck; a completed escrow
///    settlement is recorded as RailSettlement. Beneficiary credit and
///    end-to-end completion are NEVER minted — no authenticated
///    beneficiary-credit channel exists on this path.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before the escrow state may
///    advance to Released / Settled / Refunded. Absent, conflicting or
///    ambiguous authority fails closed before the chain call.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: escrow entities carry
///    depositor/beneficiary ids and destination accounts but no
///    authenticated instruction-of-record baseline; destination fields
///    are bound into the dedupe instruction hash instead.
///  - <see cref="InMemoryAtomicityGuard"/>: each operation is a single
///    chain submission, not a multi-leg atomic operation.
/// </summary>
internal static class SovereignEscrowTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated operation instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Begin a deduplicated execution for an escrow money operation.
    /// Returns the gate result — callers MUST fail closed when
    /// <c>!Granted</c>.
    /// </summary>
    public static Task<ExecutionGateResult> TryBeginAsync(
        string escrowId, string operation, string instructionDetail, string executionId, CancellationToken ct)
        => DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(escrowId, InstructionHash($"sesc|{operation}|{instructionDetail}|{escrowId}")),
            executionId, "SOVEREIGN-ESCROW", ct);

    /// <summary>
    /// Record chain/settlement evidence as an independent fact.
    /// TransportAck for chain acceptance; RailSettlement for completed
    /// escrow settlement. BeneficiaryCredit / EndToEndCompletion are
    /// never minted here.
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
            FactId: $"FACT-SESC-{Guid.NewGuid():N}",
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
    /// Durable internal-outcome decision + advancement check before the
    /// escrow state may advance (Released / Settled / Refunded). The
    /// decision names exactly one next authorised action; acceptance
    /// unlocks only that leg. Returns the verdict — callers MUST fail
    /// closed when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeStateAdvanceAsync(
        string escrowId,
        string targetState,
        string evidenceRef,
        string actor,
        CancellationToken ct)
    {
        var scope = $"SovereignEscrow.{targetState}";
        var action = $"MARK_{targetState.ToUpperInvariant()}";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: escrowId,
            Scope: scope,
            ProposedOutcome: targetState.Equals("Settled", StringComparison.OrdinalIgnoreCase)
                ? ProposedInternalOutcome.InternallyFinalised
                : ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "SOVEREIGN-ESCROW" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "SovereignEscrow.Module.SovereignEscrowService",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(escrowId, scope, action, ct);
    }
}
