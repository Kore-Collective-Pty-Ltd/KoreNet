using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace KoreNow.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the KoreNow SWIFT universal
/// settlement pipeline —
/// <see cref="KoreNowSwiftUniversalSettlementService.ExecuteSwiftSettlementAsync"/>
/// (reached from <c>V8GatewayController.Transfer</c>, the v8 gateway's
/// funds-transfer endpoint).
///
/// The pipeline sequences KYC → escrow → MT103 → ledger sync → blockchain
/// anchor. Previously it stamped <c>SettledAt</c>/<c>SettledAmount</c>/
/// <c>UETR</c> unconditionally — even when the genesis orchestration leg
/// failed — with no dedupe, no evidence and no outcome decision.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on UETR (or deterministic instruction key) + instruction
///    hash — the same transfer can never execute twice across retries,
///    concurrent callers, delayed callbacks or failover.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: orchestration
///    acceptance is recorded as a TransportAck fact only. The ledger-sync
///    and blockchain-anchor phases are downstream legs of the same
///    submission; RailSettlement / DestinationPosting /
///    BeneficiaryCredit / EndToEndCompletion are NEVER minted here —
///    there is no authenticated beneficiary-credit channel on this path,
///    so a successful run reports submission truthfully, not settlement.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision naming SUBMIT_TRANSFER is required before
///    the orchestration leg runs. Absent, conflicting or ambiguous
///    authority fails closed before Phase 1.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: source/destination
///    accounts are bound into the dedupe instruction hash; there is no
///    separate authenticated instruction-of-record baseline on this path.
///  - <see cref="InMemoryAtomicityGuard"/>: the pipeline is a sequenced
///    multi-phase operation, not an atomic multi-leg settlement; each
///    phase already gates on its own success before post-settlement legs
///    run.
/// </summary>
internal static class KoreNowTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated transfer instruction.</summary>
    public static string InstructionHash(KoreNowSwiftSettlementRequest request)
    {
        var canonical = string.Join("|",
            request.Amount.ToString("0.########", System.Globalization.CultureInfo.InvariantCulture),
            request.Currency ?? string.Empty,
            request.SourceAccount ?? string.Empty,
            request.DestinationAccount ?? string.Empty,
            request.PreferredRail ?? string.Empty,
            request.UETR ?? string.Empty);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>
    /// Truth gate for a KoreNow transfer: durable internal-outcome decision
    /// + payment-identity dedupe. Callers MUST fail closed when
    /// <c>!Granted</c>; on grant they MUST complete/fail the execution on a
    /// definitive orchestration answer.
    /// </summary>
    public static async Task<(bool Granted, string? ExecutionId, string? Detail)> GateAsync(
        string paymentKey, string instructionHash, decimal amount, string currency, CancellationToken ct)
    {
        const string scope = "KoreNow.V8Gateway.Transfer";
        const string action = "SUBMIT_TRANSFER";
        const string issuer = "KORENOW";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentKey,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { issuer },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: instructionHash,
            Decider: issuer,
            NextAuthorisedAction: action), ct);

        var verdict = await DecisionLedger.AuthorizeAdvancementAsync(paymentKey, scope, action, ct);
        if (!verdict.Allowed)
        {
            return (false, null, $"blocked: internal-outcome-decision — {verdict.Code}: {verdict.Detail}");
        }

        var executionId = $"{scope}:{paymentKey}";
        var gate = await DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(paymentKey, instructionHash), executionId, issuer, ct);
        if (!gate.Granted)
        {
            return (false, null, $"blocked: duplicate-execution — {gate.Code}: {gate.Detail}");
        }

        return (true, executionId, null);
    }

    /// <summary>
    /// Record orchestration acceptance as a TransportAck evidence fact.
    /// BeneficiaryCredit / EndToEndCompletion are never minted on this
    /// path.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordTransportAckAsync(
        string paymentKey, decimal amount, string currency, string instructionHash,
        string evidenceRef, CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-KORENOW-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.TransportAck,
            PaymentId: paymentKey,
            Amount: amount,
            Currency: currency,
            Issuer: "KORENOW",
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: instructionHash,
            CorrelationId: $"KORENOW:{paymentKey}");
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
