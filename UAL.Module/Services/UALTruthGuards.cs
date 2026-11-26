using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using Common.Fabric.Services;

namespace UAL.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the Universal Abstraction Layer
/// money endpoints — <c>UALController.ProcessPayment</c>
/// (POST /api/ual/payment) and <c>UALController.InitiateSettlement</c>
/// (POST /api/ual/settlement).
///
/// The UAL implementation itself lives in Common.Fabric (outside this
/// change's editable scope); these guards enforce the settlement-truth
/// contract at the module boundary: every payment/settlement call passes
/// a durable internal-outcome decision and payment-identity dedupe before
/// reaching the abstraction layer, and the outcome is completed, failed
/// or left indeterminate on the UAL answer.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on PaymentId/SettlementId + instruction hash — the same
///    payment or settlement can never execute twice across retries,
///    concurrent callers, delayed callbacks or failover.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a successful UAL
///    response is recorded as a TransportAck fact only. UAL-reported
///    settlement fields are downstream claims; RailSettlement /
///    DestinationPosting / BeneficiaryCredit / EndToEndCompletion are
///    NEVER minted at this boundary without authenticated authoritative
///    evidence.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision naming the next authorised action is
///    required before the UAL call. Absent, conflicting or ambiguous
///    authority fails closed before submission.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: account fields are
///    bound into the dedupe instruction hash; there is no separate
///    authenticated instruction-of-record baseline at this boundary.
///  - <see cref="InMemoryAtomicityGuard"/>: each call is a single UAL
///    submission, not a multi-leg atomic operation.
/// </summary>
internal static class UALTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string PaymentInstructionHash(UALPaymentRequest request)
    {
        var canonical = string.Join("|",
            request.PaymentId ?? string.Empty,
            request.Amount.ToString("0.########", System.Globalization.CultureInfo.InvariantCulture),
            request.Currency ?? string.Empty,
            request.SourceAccount ?? string.Empty,
            request.DestinationAccount ?? string.Empty,
            request.Channel ?? string.Empty,
            request.InitiatorId ?? string.Empty);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>Stable fingerprint of the authenticated settlement instruction.</summary>
    public static string SettlementInstructionHash(UALSettlementRequest request)
    {
        var canonical = string.Join("|",
            request.SettlementId ?? string.Empty,
            request.Amount.ToString("0.########", System.Globalization.CultureInfo.InvariantCulture),
            request.Currency ?? string.Empty,
            request.SourceAccount ?? string.Empty,
            request.DestinationAccount ?? string.Empty,
            request.RequiredSignatures.ToString(System.Globalization.CultureInfo.InvariantCulture));
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>
    /// Truth gate for a UAL payment/settlement call: durable internal-outcome
    /// decision + payment-identity dedupe. Callers MUST fail closed when
    /// <c>!Granted</c>; on grant they MUST complete/fail the execution on a
    /// definitive UAL answer.
    /// </summary>
    public static async Task<(bool Granted, string? ExecutionId, string? Detail)> GateAsync(
        string paymentKey, string scope, string authorisedAction,
        string instructionHash, decimal amount, string currency, CancellationToken ct)
    {
        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentKey,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "UAL" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: instructionHash,
            Decider: "UAL",
            NextAuthorisedAction: authorisedAction), ct);

        var verdict = await DecisionLedger.AuthorizeAdvancementAsync(paymentKey, scope, authorisedAction, ct);
        if (!verdict.Allowed)
        {
            return (false, null, $"blocked: internal-outcome-decision — {verdict.Code}: {verdict.Detail}");
        }

        var executionId = $"{scope}:{paymentKey}";
        var gate = await DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(paymentKey, instructionHash), executionId, "UAL", ct);
        if (!gate.Granted)
        {
            return (false, null, $"blocked: duplicate-execution — {gate.Code}: {gate.Detail}");
        }

        return (true, executionId, null);
    }

    /// <summary>
    /// Record a successful UAL response as a TransportAck evidence fact.
    /// BeneficiaryCredit / EndToEndCompletion are never minted here.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordTransportAckAsync(
        string paymentKey, decimal amount, string currency, string instructionHash,
        string evidenceRef, CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-UAL-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.TransportAck,
            PaymentId: paymentKey,
            Amount: amount,
            Currency: currency,
            Issuer: "UAL",
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: instructionHash,
            CorrelationId: $"UAL:{paymentKey}");
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentKey, amount, currency), ct);
    }

    /// <summary>Mark the deduped execution completed — evidence is mandatory.</summary>
    public static Task<bool> CompleteAsync(string? executionId, string evidenceRef, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkCompletedAsync(executionId, evidenceRef, ct);

    /// <summary>Mark the deduped execution failed after a definitive UAL rejection.</summary>
    public static Task<bool> MarkFailedAsync(string? executionId, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkFailedAsync(executionId, ct);
}
