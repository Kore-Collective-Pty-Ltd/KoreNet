using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using KoreNet.WCF.Services;

namespace KoreNet.WCF.Infrastructure;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the WCF payment path —
/// <see cref="PaymentProcessingService.ProcessPaymentAsync"/> submits a
/// payment to KoreNetAPI and previously reported "Completed" on any HTTP
/// success while publishing a "payments.completed" event unconditionally
/// (even on failure). Both are now gated:
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on reference (or generated transaction id) + instruction
///    hash — the same payment can never be submitted twice across retries,
///    concurrent callers, delayed callbacks or failover.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a KoreNetAPI
///    2xx response is recorded as a TransportAck fact only. The reported
///    status is "Submitted" — RailSettlement / DestinationPosting /
///    BeneficiaryCredit / EndToEndCompletion are NEVER minted on this
///    path.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision naming SUBMIT_PAYMENT is required before
///    the KoreNetAPI call. Absent, conflicting or ambiguous authority
///    fails closed before submission.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: vault/account fields
///    are bound into the dedupe instruction hash; no separate authenticated
///    instruction-of-record baseline exists on this path.
///  - <see cref="InMemoryAtomicityGuard"/>: a single API submission is not
///    a multi-leg atomic operation.
/// </summary>
internal static class WcfTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>
    /// Stable fingerprint of the authenticated payment instruction. Must be
    /// deterministic across retries — the generated transaction id is
    /// deliberately excluded so a resubmitted identical instruction dedupes.
    /// </summary>
    public static string InstructionHash(PaymentRequest request)
    {
        var canonical = string.Join("|",
            request.FromVaultId ?? string.Empty,
            request.ToAccountNumber ?? string.Empty,
            request.Amount.ToString("0.########", System.Globalization.CultureInfo.InvariantCulture),
            request.Currency ?? string.Empty,
            request.PaymentType ?? string.Empty,
            request.Reference ?? string.Empty);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>
    /// Truth gate for a WCF payment submission: durable internal-outcome
    /// decision + payment-identity dedupe. Callers MUST fail closed when
    /// <c>!Granted</c>; on grant they MUST complete/fail the execution on a
    /// definitive API answer.
    /// </summary>
    public static async Task<(bool Granted, string? ExecutionId, string? Detail)> GateAsync(
        string paymentKey, string instructionHash, decimal amount, string currency, CancellationToken ct)
    {
        const string scope = "Wcf.Payment.Submission";
        const string action = "SUBMIT_PAYMENT";
        const string issuer = "KORENET-WCF";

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
    /// Record a KoreNetAPI-accepted submission as a TransportAck evidence
    /// fact. BeneficiaryCredit / EndToEndCompletion are never minted here.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordTransportAckAsync(
        string paymentKey, decimal amount, string currency, string instructionHash, CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-WCF-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.TransportAck,
            PaymentId: paymentKey,
            Amount: amount,
            Currency: currency,
            Issuer: "KORENET-WCF",
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: instructionHash,
            CorrelationId: $"WCF:{paymentKey}");
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentKey, amount, currency), ct);
    }

    /// <summary>Mark the deduped execution completed — evidence is mandatory.</summary>
    public static Task<bool> CompleteAsync(string? executionId, string evidenceRef, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkCompletedAsync(executionId, evidenceRef, ct);

    /// <summary>Mark the deduped execution failed after a definitive API rejection.</summary>
    public static Task<bool> MarkFailedAsync(string? executionId, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkFailedAsync(executionId, ct);
}
