using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using EmiratesIslamicBank.Module.Models;

namespace EmiratesIslamicBank.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the Emirates Islamic Bank
/// direct-settlement money path —
/// <see cref="EIBDirectSettlementService.ExecuteDirectSettlementAsync"/>
/// dispatches to Flexcube / UAE-IPS / WPS / SWIFT endpoints and previously
/// let InternalTransfer and UaeIps report "COMPLETED"/Settled on any HTTP
/// 2xx with no settlement evidence.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
///    dedupe on transaction id (caller-supplied or generated) +
///    instruction hash — the same settlement can never execute twice
///    across retries, concurrent callers, delayed callbacks or failover.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a bank/payment-API
///    2xx response is recorded as a TransportAck fact only.
///    RailSettlement / DestinationPosting / BeneficiaryCredit /
///    EndToEndCompletion are NEVER minted here — the adapters have no
///    authenticated beneficiary-credit channel.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision naming SUBMIT_SETTLEMENT is required
///    before any bank submission. Absent, conflicting or ambiguous
///    authority fails closed before the rail call.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: destination fields
///    are bound into the dedupe instruction hash; there is no separate
///    authenticated instruction-of-record baseline on this path.
///  - <see cref="InMemoryAtomicityGuard"/>: each call is a single rail
///    submission, not a multi-leg atomic operation.
/// </summary>
internal static class EIBTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated settlement instruction.</summary>
    public static string InstructionHash(EIBDirectSettlementRequest request, string transactionId)
    {
        var canonical = string.Join("|",
            transactionId,
            request.SourceAccountNumber ?? string.Empty,
            request.DestinationAccountNumber ?? string.Empty,
            request.DestinationBankBic ?? string.Empty,
            request.Amount.ToString("0.########", System.Globalization.CultureInfo.InvariantCulture),
            request.Currency ?? string.Empty,
            request.PaymentPurpose ?? string.Empty,
            request.BeneficiaryName ?? string.Empty,
            request.RemittanceInfo ?? string.Empty,
            request.TransferType.ToString());
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>
    /// Truth gate for an EIB direct settlement: durable internal-outcome
    /// decision + payment-identity dedupe. Callers MUST fail closed when
    /// <c>!Granted</c>; on grant they MUST complete/fail the execution on a
    /// definitive bank answer.
    /// </summary>
    public static async Task<(bool Granted, string? ExecutionId, string? Detail)> GateAsync(
        string paymentKey, string instructionHash, decimal amount, string currency, CancellationToken ct)
    {
        const string scope = "EIB.DirectSettlement.Submission";
        const string action = "SUBMIT_SETTLEMENT";
        const string issuer = "EMIRATES-ISLAMIC-BANK";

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
    /// Record a bank/payment-API-accepted submission as a TransportAck
    /// evidence fact. BeneficiaryCredit / EndToEndCompletion are never
    /// minted on this path.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordTransportAckAsync(
        string paymentKey, decimal amount, string currency, string instructionHash,
        string evidenceRef, CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-EIB-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.TransportAck,
            PaymentId: paymentKey,
            Amount: amount,
            Currency: currency,
            Issuer: "EMIRATES-ISLAMIC-BANK",
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTime.UtcNow,
            PayloadHash: instructionHash,
            CorrelationId: $"EIB:{paymentKey}");
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentKey, amount, currency), ct);
    }

    /// <summary>Mark the deduped execution completed — evidence is mandatory.</summary>
    public static Task<bool> CompleteAsync(string? executionId, string evidenceRef, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkCompletedAsync(executionId, evidenceRef, ct);

    /// <summary>Mark the deduped execution failed after a definitive bank rejection.</summary>
    public static Task<bool> MarkFailedAsync(string? executionId, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkFailedAsync(executionId, ct);
}
