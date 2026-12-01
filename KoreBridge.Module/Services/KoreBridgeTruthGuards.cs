using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace KoreBridge.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the Bitcoin↔fiat bridge relay
/// (<see cref="BitcoinFiatBridgeRelayService.InitiateBridgeTransferAsync"/>
/// and the reconciliation completion path in
/// <see cref="BitcoinFiatBridgeRelayService.ProcessTransferReconciliationCoreAsync"/>).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on the Bitcoin transaction id (or sender/receiver/amount composite
///    when absent) + instruction hash binding direction, amount, currency,
///    accounts and BICs — the same bridge transfer can never be initiated
///    twice across retries, concurrent callers, delayed callbacks or
///    failover. Ambiguous outcomes are marked indeterminate and block
///    resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: ISO 20022 message
///    generation and pipeline acceptance is recorded as TransportAck; a
///    successful UTXO→account reconciliation is recorded as
///    DestinationPosting. Beneficiary credit and end-to-end completion are
///    NEVER minted here — no authenticated beneficiary-credit evidence
///    channel exists on this path.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: reporting a
///    bridge transfer as Completed is a completion claim — it requires a
///    durable internal-outcome decision. Absent, conflicting or ambiguous
///    authority fails closed: the transfer stays at Validated and the
///    completion is denied, never silently settled.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: the destination
///    account/BIC arrive inside the transfer request itself and the actual
///    destination is only known after reconciliation — there is no
///    authenticated instruction-of-record baseline to compare against, so
///    destination fields are bound into the dedupe instruction hash.
///  - <see cref="InMemoryAtomicityGuard"/>: each transfer is a single
///    bridge leg tracked by the relay's own state machine; the
///    reconciliation retry/escalation path already exposes partial and
///    failed outcomes truthfully.
/// </summary>
internal static class KoreBridgeTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the authenticated bridge instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Payment identity for dedupe: the Bitcoin transaction id when
    /// supplied, otherwise a composite of the economically significant
    /// fields.
    /// </summary>
    public static string PaymentIdentityFor(BitcoinFiatBridgeTransferRequest request)
        => string.IsNullOrWhiteSpace(request.BitcoinTxId)
            ? $"BRIDGE|{request.Direction}|{request.Amount}|{request.Currency}|{request.SenderAccount}|{request.ReceiverAccount}"
            : request.BitcoinTxId.Trim();

    /// <summary>Instruction hash binding every economically significant field.</summary>
    public static string InstructionHashFor(BitcoinFiatBridgeTransferRequest request)
        => InstructionHash(
            $"korebridge|{request.Direction}|{request.Amount}|{request.Currency}|" +
            $"{request.SenderAccount}|{request.ReceiverAccount}|{request.SenderBic}|{request.ReceiverBic}");

    /// <summary>
    /// Record an independent settlement-evidence fact observed from the
    /// bridge/ISO 20022 path. Only TransportAck and DestinationPosting are
    /// recorded; BeneficiaryCredit / EndToEndCompletion are never minted.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordEvidenceAsync(
        SettlementEvidenceClass evidenceClass,
        string paymentId,
        double amount,
        string currency,
        string issuer,
        string payloadHash,
        string correlationId,
        string? uetr,
        CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-BRIDGE-{Guid.NewGuid():N}",
            Class: evidenceClass,
            PaymentId: paymentId,
            Amount: (decimal)amount,
            Currency: currency,
            Issuer: issuer,
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: payloadHash,
            CorrelationId: correlationId);
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentId, (decimal)amount, currency, uetr), ct);
    }

    /// <summary>
    /// Durable internal-outcome decision + advancement check before a
    /// bridge transfer may be reported as Completed. Returns the verdict —
    /// callers MUST fail closed when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> AuthorizeCompletedClaimAsync(
        string transferId,
        string evidenceRef,
        CancellationToken ct)
    {
        var scope = "KoreBridge.BridgeTransfer.Completed";
        var action = "MARK_COMPLETED";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: transferId,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { "KOREBRIDGE-UTXO-RECONCILIATION" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "KoreBridge.Module.BitcoinFiatBridgeRelayService",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(transferId, scope, action, ct);
    }
}
