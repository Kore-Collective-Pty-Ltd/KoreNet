using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace Escrow.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the escrow release path —
/// <see cref="EscrowService.ReleaseEscrowAsync"/> moves funded escrow
/// value to the payee through the Fabric settlement layer and marks the
/// escrow RELEASED.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on escrow id + instruction hash binding payee, amount,
///    currency — the same release can never execute twice across
///    retries, concurrent callers, delayed callbacks or failover.
///    Ambiguous outcomes are marked indeterminate and block resubmission
///    until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a confirmed
///    Fabric settlement credit is recorded as a DestinationPosting fact
///    (internal ledger posting observed via the settlement layer).
///    Beneficiary credit is never minted — the payee credit is an
///    internal account posting, not authenticated external
///    beneficiary-credit evidence.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before the escrow may advance
///    to RELEASED. Absent, conflicting or ambiguous authority fails
///    closed.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: escrow records carry
///    payer/payee ids but no authenticated instruction-of-record naming
///    the required destination; destination fields are bound into the
///    dedupe instruction hash instead.
///  - <see cref="InMemoryAtomicityGuard"/>: release is a single-leg
///    operation (one Fabric credit), not a multi-leg atomic operation.
/// </summary>
internal static class EscrowTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated release instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Record the Fabric settlement credit as a DestinationPosting fact —
    /// an internal ledger posting, never beneficiary credit.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordDestinationPostingAsync(
        string paymentId,
        decimal amount,
        string currency,
        string issuer,
        string payloadHash,
        string correlationId,
        CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-ESC-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.DestinationPosting,
            PaymentId: paymentId,
            Amount: amount,
            Currency: currency,
            Issuer: issuer,
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTime.UtcNow,
            PayloadHash: payloadHash,
            CorrelationId: correlationId);
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentId, amount, currency), ct);
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before the
    /// escrow may advance to RELEASED. The decision names exactly one next
    /// authorised action; acceptance unlocks only that leg. Returns the
    /// verdict — callers MUST fail closed when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeReleaseAsync(
        string paymentId,
        string evidenceRef,
        string releaserId,
        CancellationToken ct)
    {
        var scope = "EscrowRelease";
        var action = "MARK_RELEASED";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "ESCROW-MODULE" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "Escrow.Module.EscrowService",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before the
    /// escrow may advance to REFUNDED. Mirrors <see cref="AuthorizeReleaseAsync"/>
    /// under the EscrowRefund scope — the refund credit back to the payer is
    /// an internal credit, never beneficiary-credit evidence.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeRefundAsync(
        string paymentId,
        string evidenceRef,
        string refunderId,
        CancellationToken ct)
    {
        var scope = "EscrowRefund";
        var action = "MARK_REFUNDED";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallyCredited,
            CandidateAuthorities: new[] { "ESCROW-MODULE" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "Escrow.Module.EscrowService",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }
}
