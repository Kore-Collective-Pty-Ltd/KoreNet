using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    /// <summary>
    /// TRUTH-ADOPT settlement-truth guards for the TreasuryCryptoPurchase
    /// orchestrator (<see cref="TreasuryCryptoPurchaseOrchestrator"/>).
    ///
    /// Process-wide guard instances resolved through
    /// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
    /// directory is configured (PaymentTruth:StoreDirectory /
    /// SettlementTruth:DurableStoreDirectory or KORENET_PAYMENT_TRUTH_STORE_DIR
    /// and friends), in-memory only for non-production hosts — Production
    /// without a durable path fails closed at resolution.
    ///
    /// Wired controls:
    ///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity
    ///    dedupe on the execute leg (correlation id + instruction hash binding
    ///    amount, destination wallet, network, asset, rail and idempotency
    ///    key) — the same approved intent can never execute twice across
    ///    retries, concurrent callers, delayed callbacks or failover.
    ///    Ambiguous outcomes (timeouts, post-submit failures, denied claims)
    ///    are marked indeterminate and block resubmission until resolved
    ///    with evidence.
    ///  - <see cref="InMemorySettlementEvidenceRegister"/>: downstream rail
    ///    and chain evidence observed during execution is recorded as
    ///    independent facts — TransportAck (Fedwire OMAD), RailSettlement
    ///    (Fedwire settlement report) and DestinationPosting (required
    ///    on-chain confirmations on the instructed ERC20 wallet). The
    ///    terminal SETTLED transition requires a recorded RailSettlement
    ///    fact; COMPLETED additionally requires the confirmed-delivery
    ///    fact. BeneficiaryCredit / EndToEndCompletion are NEVER minted
    ///    here — no authenticated beneficiary-credit evidence channel
    ///    exists on this path.
    ///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/>: a durable
    ///    internal-outcome decision is required before internal outcomes
    ///    (liquidity-pool credit, workflow completion) may advance the
    ///    intent. Absent, conflicting or ambiguous authority fails closed —
    ///    the intent remains at the last evidenced state.
    ///
    /// Not wired (documented, not vacuous):
    ///  - <see cref="BeneficiaryDestinationInvariant"/>: the destination is a
    ///    whitelisted, compliance-checked ERC20 wallet bound into the
    ///    instruction hash at intent creation; this path has no
    ///    beneficiary-account mandate semantics beyond that binding.
    ///  - <see cref="InMemoryAtomicityGuard"/>: the workflow is a linear
    ///    pipeline of individually persisted legs, not a multi-leg atomic
    ///    operation; partial outcomes are exposed via indeterminate marking
    ///    and the truthful status projection.
    /// </summary>
    internal static class TreasuryCryptoPurchaseTruthGuards
    {
        public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
        public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
        public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

        /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
        public static string InstructionHash(string canonical)
            => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

        /// <summary>
        /// Record an independent settlement-evidence fact. Only classes this
        /// path can actually evidence are accepted downstream — transport
        /// ack, rail settlement and destination posting observed from the
        /// Fedwire/chain pipeline. BeneficiaryCredit / EndToEndCompletion
        /// are never minted here: they would be rejected by the register
        /// anyway (no authenticated, authoritative credit evidence exists
        /// on this path), and minting them would be a false claim.
        /// </summary>
        public static Task<EvidenceAcceptanceResult> RecordEvidenceAsync(
            SettlementEvidenceClass evidenceClass,
            string paymentId,
            decimal amount,
            string currency,
            string issuer,
            string payloadHash,
            string correlationId,
            CancellationToken ct)
        {
            var fact = new SettlementEvidenceFact(
                FactId: $"FACT-TCP-{Guid.NewGuid():N}",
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
                fact, new PaymentIdentity(paymentId, amount, currency), ct);
        }

        /// <summary>
        /// Durable internal-outcome decision + advancement check before an
        /// internal outcome may advance the workflow. The decision names
        /// exactly one next authorised action; acceptance unlocks only that
        /// leg. Returns the verdict — callers MUST fail closed when
        /// <c>!Allowed</c>.
        /// </summary>
        public static async Task<AdvancementVerdict> AuthorizeInternalOutcomeAsync(
            string paymentId,
            string scope,
            ProposedInternalOutcome outcome,
            string evidenceRef,
            string authority,
            string nextAction,
            CancellationToken ct)
        {
            await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
                PaymentId: paymentId,
                Scope: scope,
                ProposedOutcome: outcome,
                CandidateAuthorities: new[] { authority },
                RuleId: PaymentTruthControls.RuleId,
                RuleVersion: PaymentTruthControls.RuleVersion,
                EvidenceRef: evidenceRef,
                Decider: "Common.Fabric.TreasuryCryptoPurchase",
                NextAuthorisedAction: nextAction), ct);

            return await DecisionLedger.AuthorizeAdvancementAsync(paymentId, scope, nextAction, ct);
        }
    }
}
