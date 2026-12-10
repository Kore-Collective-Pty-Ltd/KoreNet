using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the GBCC 7-layer pipeline —
/// specifically the L4 bank-confirmation evidence boundary and the L5
/// Recognition → Settlement ledger promotion.
///
/// Process-wide in-memory implementations of the
/// Common.Fabric/SettlementTruth contracts; production deployments must
/// back them with a durable store — the fail-closed semantics are
/// identical.
///
/// Wired controls:
///  - <see cref="InMemorySettlementEvidenceRegister"/>: a bank-confirmed
///    observation from the Fabric Data reconciliation endpoint is
///    recorded as a RailSettlement fact. Settlement-ledger promotion
///    requires that fact — internal recognition entries and caller-
///    asserted references never satisfy it.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
///    internal-outcome decision is required before PROMOTE_TO_SETTLEMENT
///    may advance the ledger workflow. Absent, conflicting or ambiguous
///    authority fails closed.
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: settlement promotion
///    dedupes on payment identity (KoreId/UETR) + instruction hash binding
///    sender/receiver accounts, amount, currency and UETR — a mutated
///    destination is a different instruction, never a retry.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: the pipeline carries
///    sender/receiver account numbers but no authenticated
///    instruction-of-record naming the required destination; destination
///    fields are bound into the dedupe instruction hash instead.
///  - <see cref="InMemoryAtomicityGuard"/>: promotion is a single-ledger
///    transition, not a multi-leg atomic operation.
/// </summary>
internal static class GbccTruthGuards
{
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();

    /// <summary>Payment identity: KoreId is canonical; fall back to transaction id.</summary>
    public static string PaymentIdentityFor(string? koreId, string? transactionId, string? uetr)
        => !string.IsNullOrWhiteSpace(koreId) ? koreId.Trim()
            : !string.IsNullOrWhiteSpace(uetr) ? uetr.Trim()
            : transactionId?.Trim() ?? "UNKNOWN";

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Record bank-observed rail-settlement evidence for a transaction.
    /// RailSettlement is the strongest fact this path can evidence —
    /// beneficiary credit is never minted here.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordRailSettlementAsync(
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
            FactId: $"FACT-GBCC-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.RailSettlement,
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
    /// Settlement-ledger promotion requires an independently recorded
    /// settlement evidence fact (RailSettlement or DestinationPosting).
    /// </summary>
    public static async Task<bool> HasSettlementEvidenceAsync(
        string paymentId, decimal amount, string currency, CancellationToken ct = default)
    {
        var projection = await EvidenceRegister.ProjectAsync(paymentId, ct);
        return projection.RailSettled || projection.DestinationPosted;
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before the
    /// settlement-ledger promotion may advance the workflow. The decision
    /// names exactly one next authorised action; acceptance unlocks only
    /// that leg. Returns the verdict — callers MUST fail closed when
    /// <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeSettlementPromotionAsync(
        string paymentId,
        string evidenceRef,
        CancellationToken ct)
    {
        var scope = "GbccSettlementPromotion";
        var action = "PROMOTE_TO_SETTLEMENT";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: paymentId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "GBCC-L5-LEDGER" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "GBCC.TransactionFlow.L5LedgerAuthority",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, action, ct);
    }
}
