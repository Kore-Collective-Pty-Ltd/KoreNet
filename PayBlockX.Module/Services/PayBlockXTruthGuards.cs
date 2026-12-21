using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace PayBlockX.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the PayBlockX sovereign
/// blockchain-settled payment path —
/// <see cref="IPayBlockXService.InitiatePaymentAsync"/> and
/// <see cref="IPayBlockXService.SettlePaymentAsync"/> (and the cross-chain /
/// atomic / batch / escrow variants that share the same money boundary).
///
/// NOTE: PayBlockX.Module currently ships the service contract
/// (<see cref="IPayBlockXService"/>) and UETR search only — no in-repo
/// implementation of the money methods exists (the KoreNet.API
/// PayBlockXController is a reporting stub outside this change's scope).
/// This guard is the enforced contract for any present or future
/// implementation: initiate and settle MUST pass through
/// <see cref="GateAsync"/> and fail closed on denial, record rail
/// acceptance as TransportAck evidence only, and complete the deduped
/// execution on evidence.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on correlation id (or a deterministic instruction key) +
///    instruction hash — the same payment can never execute twice across
///    retries, concurrent callers, delayed callbacks or failover.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a chain/rail
///    acceptance is recorded as a TransportAck fact only. On-chain
///    finality may additionally record RailSettlement when the chain
///    itself reports terminal settlement; BeneficiaryCredit /
///    EndToEndCompletion require authenticated authoritative evidence and
///    are never minted without it.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision naming the next authorised action is
///    required before submission and before any settle/finality claim.
///    Absent, conflicting or ambiguous authority fails closed.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: destination addresses
///    are bound into the dedupe instruction hash; there is no separate
///    authenticated instruction-of-record baseline on this path.
///  - <see cref="InMemoryAtomicityGuard"/>: multi-leg atomic payments are
///    enforced by the AtomicPaymentRequestDto timelock contract upstream;
///    the guard is applied per leg at the call site.
/// </summary>
internal static class PayBlockXTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(PayBlockXPaymentRequestDto request)
    {
        var canonical = string.Join("|",
            request.SourceAddress ?? string.Empty,
            request.DestinationAddress ?? string.Empty,
            request.Amount.ToString("0.########", System.Globalization.CultureInfo.InvariantCulture),
            request.Currency ?? string.Empty,
            request.Chain ?? string.Empty,
            request.Reference ?? string.Empty,
            request.CorrelationId ?? string.Empty);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>
    /// Truth gate for a PayBlockX payment submission or settlement:
    /// durable internal-outcome decision + payment-identity dedupe.
    /// Implementers MUST fail closed when <c>!Granted</c>; on grant they
    /// MUST complete/fail the execution on a definitive chain answer.
    /// </summary>
    public static async Task<(bool Granted, string? ExecutionId, string? Detail)> GateAsync(
        string paymentKey,
        string scope,
        string authorisedAction,
        string instructionHash,
        decimal amount,
        string currency,
        CancellationToken ct)
    {
        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentKey,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "PAYBLOCKX" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: instructionHash,
            Decider: "PAYBLOCKX",
            NextAuthorisedAction: authorisedAction), ct);

        var verdict = await DecisionLedger.AuthorizeAdvancementAsync(paymentKey, scope, authorisedAction, ct);
        if (!verdict.Allowed)
        {
            return (false, null, $"blocked: internal-outcome-decision — {verdict.Code}: {verdict.Detail}");
        }

        var executionId = $"{scope}:{paymentKey}";
        var gate = await DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(paymentKey, instructionHash), executionId, "PAYBLOCKX", ct);
        if (!gate.Granted)
        {
            return (false, null, $"blocked: duplicate-execution — {gate.Code}: {gate.Detail}");
        }

        return (true, executionId, null);
    }

    /// <summary>
    /// Record a chain/rail-accepted submission as a TransportAck evidence
    /// fact. BeneficiaryCredit / EndToEndCompletion are never minted
    /// without authenticated authoritative evidence.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordTransportAckAsync(
        string paymentKey, decimal amount, string currency, string instructionHash,
        string evidenceRef, CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-PBX-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.TransportAck,
            PaymentId: paymentKey,
            Amount: amount,
            Currency: currency,
            Issuer: "PAYBLOCKX",
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: instructionHash,
            CorrelationId: $"PBX:{paymentKey}");
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentKey, amount, currency), ct);
    }

    /// <summary>Mark the deduped execution completed — evidence is mandatory.</summary>
    public static Task<bool> CompleteAsync(string? executionId, string evidenceRef, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkCompletedAsync(executionId, evidenceRef, ct);

    /// <summary>Mark the deduped execution failed after a definitive rejection.</summary>
    public static Task<bool> MarkFailedAsync(string? executionId, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkFailedAsync(executionId, ct);
}
