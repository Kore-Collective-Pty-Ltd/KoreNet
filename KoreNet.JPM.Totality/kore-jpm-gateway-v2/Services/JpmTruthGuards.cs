using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using KoreNet.JPM.Gateway.Models;

namespace KoreNet.JPM.Gateway.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the JPM Totality gateway payment
/// paths — <see cref="JPMPaymentGatewayService.InitiatePaymentAsync"/> (which
/// also covers <see cref="JPMPaymentGatewayService.BatchProcessPaymentsAsync"/>)
/// and the four rail-specific entry points
/// (ProcessSwift/Fedwire/ACHPayment/RTPPaymentAsync) that the controller
/// exposes directly.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on caller-supplied PaymentId (or a deterministic
///    instruction-derived key when absent) + instruction hash — the same
///    payment can never be submitted to JPM twice across retries,
///    concurrent callers, delayed callbacks or failover. Ambiguous rail
///    outcomes stay InFlight/Indeterminate and block resubmission.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a JPM-accepted
///    payment response is recorded as a TransportAck fact only.
///    RailSettlement / DestinationPosting / BeneficiaryCredit /
///    EndToEndCompletion are NEVER minted here — the gateway has no
///    authenticated beneficiary-credit channel, so the credit leg stays
///    outstanding (the result correctly reports Initiated, not settled).
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision naming the single next authorised action
///    is required before any JPM submission. Absent, conflicting or
///    ambiguous authority fails closed before the rail call.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: beneficiary fields
///    are bound into the dedupe instruction hash; there is no separate
///    authenticated instruction-of-record baseline on this path.
///  - <see cref="InMemoryAtomicityGuard"/>: each call is a single rail
///    submission, not a multi-leg atomic operation.
/// </summary>
internal static class JpmTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    public static string Canonicalize(JPMPaymentRequest request)
        => string.Join("|",
            request.PaymentId ?? string.Empty,
            request.Amount.ToString("0.########", CultureInfo.InvariantCulture),
            request.Currency ?? string.Empty,
            request.PaymentRail.ToString(),
            request.BeneficiaryBIC ?? string.Empty,
            request.BeneficiaryABA ?? string.Empty,
            request.BeneficiaryAccount ?? string.Empty,
            request.BeneficiaryName ?? string.Empty,
            request.OriginatorAccount ?? string.Empty,
            request.OriginatorName ?? string.Empty,
            request.OrderingCustomer ?? string.Empty,
            request.RemittanceInfo ?? string.Empty);

    /// <summary>
    /// Truth gate for a JPM submission: durable internal-outcome decision +
    /// payment-identity dedupe. Callers MUST fail closed when
    /// <c>!Granted</c>. On grant, callers MUST MarkCompleted/MarkFailed on a
    /// definitive rail answer or leave the execution InFlight on exception
    /// (fail closed — resubmission stays blocked until resolved).
    /// </summary>
    public static async Task<(bool Granted, string? ExecutionId, string? Code, string? Detail)> GateAsync(
        string paymentKey,
        string scope,
        string authorisedAction,
        string canonicalInstruction,
        string issuer,
        CancellationToken ct)
    {
        var instructionHash = InstructionHash(canonicalInstruction);

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentKey,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { issuer },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: instructionHash,
            Decider: issuer,
            NextAuthorisedAction: authorisedAction), ct);

        var verdict = await DecisionLedger.AuthorizeAdvancementAsync(paymentKey, scope, authorisedAction, ct);
        if (!verdict.Allowed)
        {
            return (false, null, verdict.Code, $"{verdict.Code}: {verdict.Detail}");
        }

        var executionId = $"{scope}:{paymentKey}";
        var gate = await DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(paymentKey, instructionHash), executionId, issuer, ct);
        if (!gate.Granted)
        {
            return (false, null, gate.Code, $"{gate.Code}: {gate.Detail}");
        }

        return (true, executionId, null, null);
    }

    /// <summary>
    /// Record a JPM-accepted rail response as a TransportAck evidence fact.
    /// BeneficiaryCredit / EndToEndCompletion are never minted on this path.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordTransportAckAsync(
        string paymentKey, decimal amount, string currency, string evidenceRef,
        string issuer, CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-JPM-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.TransportAck,
            PaymentId: paymentKey,
            Amount: amount,
            Currency: currency,
            Issuer: issuer,
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: evidenceRef,
            CorrelationId: $"JPM:{paymentKey}");
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentKey, amount, currency), ct);
    }

    /// <summary>Mark the deduped execution completed — evidence is mandatory.</summary>
    public static Task<bool> CompleteAsync(string? executionId, string evidenceRef, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkCompletedAsync(executionId, evidenceRef, ct);

    /// <summary>Mark the deduped execution failed after a definitive rail rejection.</summary>
    public static Task<bool> MarkFailedAsync(string? executionId, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkFailedAsync(executionId, ct);
}
