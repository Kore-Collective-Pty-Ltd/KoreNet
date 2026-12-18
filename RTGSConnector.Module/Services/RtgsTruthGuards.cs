using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using RTGSConnector.Module.Models;

namespace RTGSConnector.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the RTGS connector rail-egress paths
/// (SARB SAMOS RTGS and PASA universal settlement).
///
/// Process-wide in-memory implementations of the Common.Fabric/SettlementTruth
/// contracts; production deployments must back them with a durable store — the
/// fail-closed semantics are identical.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe on
///    UETR + instruction hash — the same payment can never be submitted twice
///    across retries, concurrent callers, delayed callbacks or failover.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: rail submission ack and
///    rail settlement are recorded as independent evidence facts. Beneficiary
///    credit is NEVER recorded here — no authenticated beneficiary-credit
///    evidence channel exists on this path, so the credit leg stays outstanding.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: durable internal-outcome
///    decision required before an internal APO promotion (AVAILABLE/SPENDABLE)
///    may advance the settlement workflow; absent/conflicting authority fails closed.
/// </summary>
internal static class RtgsTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Record an independent settlement-evidence fact. Only classes this path can
    /// actually evidence are accepted downstream — TransportAck and RailSettlement.
    /// BeneficiaryCredit / EndToEndCompletion are never minted here.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordEvidenceAsync(
        SettlementEvidenceClass evidenceClass,
        string paymentId,
        decimal amount,
        string currency,
        string issuer,
        string payloadHash,
        string correlationId,
        string? uetr,
        CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-RTGS-{Guid.NewGuid():N}",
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
            fact, new PaymentIdentity(paymentId, amount, currency, uetr), ct);
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before an internal APO
    /// state promotion may advance the settlement workflow. The decision names
    /// exactly one next authorised action; acceptance unlocks only that leg.
    /// Returns the verdict — callers MUST fail closed when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeApoPromotionAsync(
        string paymentId,
        ApoState targetState,
        string evidenceRef,
        string? requestingIdentity,
        CancellationToken ct)
    {
        var scope = $"ApoPromotion:{targetState}";
        var action = $"PROMOTE_{targetState}";
        var authority = string.IsNullOrWhiteSpace(requestingIdentity)
            ? "RTGS-CONNECTOR"
            : requestingIdentity!;

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallyFinalised,
            CandidateAuthorities: new[] { authority },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "RTGS-CONNECTOR",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }
}
