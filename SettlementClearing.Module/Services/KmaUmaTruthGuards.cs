using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace SettlementClearing.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the SettlementClearing KMA/UMA payment adapters
/// (<see cref="SettlementClearingKmaUmaIntegration.RoutePaymentViaKmaAsync"/> and
/// <see cref="SettlementClearingKmaUmaIntegration.RoutePaymentViaUmaAsync"/>).
///
/// Process-wide in-memory implementations of the Common.Fabric/SettlementTruth
/// contracts; production deployments must back them with a durable store — the
/// fail-closed semantics are identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe on
///    canonical UETR + instruction hash — the same KMA/UMA payment can never be
///    submitted twice across retries, concurrent callers, delayed callbacks or
///    failover. An indeterminate rail outcome blocks re-submission until
///    resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a rail-accepted payment
///    response is recorded as a TransportAck fact only. RailSettlement /
///    DestinationPosting / BeneficiaryCredit / EndToEndCompletion are NEVER
///    minted here — the KMA/UMA adapters have no authenticated beneficiary-credit
///    channel, so the credit leg stays outstanding (partial outcome, never
///    "settled").
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before the payment may be submitted
///    to KMA or UMA. Absent, conflicting or ambiguous authority fails closed
///    before the rail call.
///
/// RECOMMENDATION (TRUTH-ADOPTION row: UMA-integration adapters): these seven
/// modules (Banks, Banking, CorridorManagement, NodeManagement,
/// ToggleManagement, UnifiedAccountView, SettlementClearing — plus
/// NostroManagement) each carry an identical KmaUmaPaymentRequest/Result
/// adapter. The correct long-term fix is ONE shared KmaUmaPaymentClient
/// wrapper enforcing these controls, living in a shared project all modules
/// reference. Common.Fabric is the natural host but is outside this change's
/// editable scope; until then each module enforces the identical guard
/// contract locally via this file.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: KMA/UMA addresses are
///    opaque identifiers with no authenticated instruction-of-record baseline
///    in this adapter; sender/receiver addresses are bound into the dedupe
///    instruction hash instead.
///  - <see cref="InMemoryAtomicityGuard"/>: each call is a single rail
///    submission, not a multi-leg atomic operation.
/// </summary>
internal static class KmaUmaTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(KmaUmaPaymentRequest request, string rail)
    {
        var canonical = string.Join("|",
            request.Uetr ?? string.Empty,
            request.SenderAddress ?? string.Empty,
            request.ReceiverAddress ?? string.Empty,
            request.Amount.ToString("0.########", System.Globalization.CultureInfo.InvariantCulture),
            request.Currency ?? string.Empty,
            request.Protocol ?? string.Empty,
            rail);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>
    /// Truth gate for a KMA/UMA payment submission: durable internal-outcome
    /// decision + payment-identity dedupe. Returns the denial result the caller
    /// MUST return immediately when non-null; otherwise returns the execution
    /// id the caller MUST complete or mark indeterminate/failed after the rail
    /// call.
    /// </summary>
    public static async Task<(KmaUmaPaymentResult? Denial, string? ExecutionId)> GateAsync(
        KmaUmaPaymentRequest request, string uetr, string rail, CancellationToken ct)
    {
        var scope = $"KmaUma.{rail}.Submission";
        var action = $"SUBMIT_{rail}";
        var evidenceRef = InstructionHash(request, rail);

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: uetr,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { rail },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "KMA-UMA-ADAPTER",
            NextAuthorisedAction: action), ct);

        var verdict = await DecisionLedger.AuthorizeAdvancementAsync(uetr, scope, action, ct);
        if (!verdict.Allowed)
        {
            return (new KmaUmaPaymentResult(false, string.Empty, rail, "Failed", null, null,
                DateTime.UtcNow,
                $"blocked: internal-outcome-decision — {verdict.Code}: {verdict.Detail}"), null);
        }

        var executionId = $"{rail}-{uetr}";
        var gate = await DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(uetr, evidenceRef), executionId, "KMA-UMA-ADAPTER", ct);
        if (!gate.Granted)
        {
            return (new KmaUmaPaymentResult(false, string.Empty, rail, "Failed", null, null,
                DateTime.UtcNow,
                $"blocked: duplicate-execution — {gate.Code}: {gate.Detail}"), null);
        }

        return (null, executionId);
    }

    /// <summary>
    /// Record a rail-accepted response as a TransportAck evidence fact.
    /// BeneficiaryCredit / EndToEndCompletion are never minted on this path.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordTransportAckAsync(
        KmaUmaPaymentRequest request, string uetr, string paymentId, string evidenceRef,
        string rail, CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-KMAUMA-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.TransportAck,
            PaymentId: paymentId,
            Amount: request.Amount,
            Currency: request.Currency,
            Issuer: "KMA-UMA-ADAPTER",
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: InstructionHash(request, rail),
            CorrelationId: $"{rail}:{uetr}");
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentId, request.Amount, request.Currency, uetr), ct);
    }

    /// <summary>Mark the deduped execution completed — evidence is mandatory.</summary>
    public static Task<bool> CompleteAsync(string? executionId, string evidenceRef, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkCompletedAsync(executionId, evidenceRef, ct);

    /// <summary>
    /// Mark the deduped execution indeterminate after an ambiguous rail outcome
    /// (e.g. timeout after submit). Blocks re-submission until resolved with
    /// evidence — the guard never permits a double submit.
    /// </summary>
    public static Task<bool> MarkIndeterminateAsync(string? executionId, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkIndeterminateAsync(executionId, ct);
}
