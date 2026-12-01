using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace KoreNet.Sovereign.Core.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the Commonwealth reserve
/// liquidity-backstop money path —
/// <see cref="CommonwealthReserveService.DisburseBackstopAsync"/> stamps
/// <c>DisbursedAtUtc</c>/<c>DisbursedAmount</c> on a drawdown, i.e. it asserts
/// money moved out of the reserve. That assertion may only be written under
/// payment-identity dedupe and a durable internal-outcome decision.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: dedupe on the
///    drawdown id + instruction hash — the same backstop disbursement can
///    never execute twice across retries, concurrent callers, delayed
///    callbacks or failover.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: the persisted
///    disbursement is recorded as a TransportAck-class fact issued by the
///    reserve service itself. BeneficiaryCredit / EndToEndCompletion are
///    NEVER minted — there is no authenticated beneficiary-credit channel
///    on this path.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision naming DISBURSE_BACKSTOP is required before
///    the disbursed state may be written. Absent, conflicting or ambiguous
///    authority fails closed — the method throws and the drawdown is never
///    marked disbursed.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: the drawdown carries a
///    purpose string, not an authenticated instruction-of-record with
///    beneficiary destination fields; reserve/amount/purpose are bound
///    into the dedupe instruction hash instead.
///  - <see cref="InMemoryAtomicityGuard"/>: a single-row EF update is not a
///    multi-leg atomic operation.
/// </summary>
internal static class CommonwealthTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated disbursement instruction.</summary>
    public static string InstructionHash(Guid drawdownId, Guid reserveId, decimal amount, string purpose)
    {
        var canonical = string.Join("|",
            drawdownId.ToString("D"),
            reserveId.ToString("D"),
            amount.ToString("0.########", System.Globalization.CultureInfo.InvariantCulture),
            purpose ?? string.Empty);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>
    /// Truth gate for a backstop disbursement: durable internal-outcome
    /// decision + payment-identity dedupe. Returns the denial detail the
    /// caller MUST fail closed on (throw), or the execution id to complete
    /// after the disbursement is persisted.
    /// </summary>
    public static async Task<(bool Granted, string? ExecutionId, string? Detail)> GateDisbursementAsync(
        Guid drawdownId, Guid reserveId, decimal amount, string purpose, CancellationToken ct)
    {
        var instructionHash = InstructionHash(drawdownId, reserveId, amount, purpose);
        var paymentKey = $"BACKSTOP-{drawdownId:D}";
        const string scope = "Commonwealth.Backstop.Disbursement";
        const string action = "DISBURSE_BACKSTOP";
        const string issuer = "COMMONWEALTH-RESERVE";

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
    /// Record the persisted disbursement as a TransportAck-class evidence
    /// fact issued by the reserve service. BeneficiaryCredit /
    /// EndToEndCompletion are never minted on this path.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordDisbursementAsync(
        Guid drawdownId, Guid reserveId, decimal amount, string purpose,
        string evidenceRef, CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-COMWEALTH-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.TransportAck,
            PaymentId: $"BACKSTOP-{drawdownId:D}",
            Amount: amount,
            Currency: string.Empty,
            Issuer: "COMMONWEALTH-RESERVE",
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: evidenceRef,
            CorrelationId: $"BACKSTOP:{drawdownId:D}");
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity($"BACKSTOP-{drawdownId:D}", amount, string.Empty), ct);
    }

    /// <summary>Mark the deduped execution completed — evidence is mandatory.</summary>
    public static Task<bool> CompleteAsync(string? executionId, string evidenceRef, CancellationToken ct)
        => executionId is null
            ? Task.FromResult(false)
            : DuplicateExecutions.MarkCompletedAsync(executionId, evidenceRef, ct);
}
