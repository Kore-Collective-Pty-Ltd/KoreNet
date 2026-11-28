using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// PAYMENT TRUTH GUARDS — TRUTH-CORE settlement-truth control library.
    ///
    /// Extends <see cref="PaymentTruthControls"/> (TRUTH-ADOPT wiring) with the five
    /// enforcement controls required by the settlement-truth directive:
    ///
    ///   1. <see cref="BeneficiaryDestinationInvariant"/> — a payment is final ONLY at the
    ///      destination the authenticated instruction (or an authorised amendment) named.
    ///      Vault delivery is final only when instructed; an uninstructed vault is a
    ///      violation; any intermediate ledger/omnibus landing is an intermediate credit,
    ///      never final.
    ///
    ///   2. <see cref="SettlementEvidenceClass"/> / <see cref="InMemorySettlementEvidenceRegister"/>
    ///      — transport ack, rail settlement, destination posting, beneficiary credit and
    ///      end-to-end completion are INDEPENDENT facts. BeneficiaryCredit requires
    ///      authenticated, authoritative evidence matching payment identity + amount +
    ///      currency. Rail finality with credit outstanding is exposed as a dual-fact
    ///      partial outcome, never collapsed into "settled".
    ///
    ///   3. <see cref="InMemoryInternalOutcomeDecisionLedger"/> — no "internally settled /
    ///      credited / finalised" or vault outcome may advance a workflow without a durable
    ///      <see cref="PaymentTruthDecisionRecord"/>. Absent, conflicting or ambiguous
    ///      authority fails closed automatically; safe reconciliation always continues. No
    ///      decision may mint beneficiary-credit evidence, and acceptance unlocks only the
    ///      named next leg.
    ///
    ///   4. <see cref="InMemoryAtomicityGuard"/> — atomic operations commit only when every
    ///      leg carries evidence. Irreversible external legs are persisted individually;
    ///      partial and indeterminate outcomes are exposed for recovery coordination; no
    ///      rollback, reversal or finality may be claimed without evidence.
    ///
    ///   5. <see cref="InMemoryDuplicateExecutionGuard"/> — payment-identity dedupe: the
    ///      same paymentId + instructionHash can never execute twice across retries,
    ///      concurrent agents, delayed callbacks or failover. An indeterminate execution
    ///      blocks re-submission until resolved with evidence.
    /// </summary>

    #region 1. Beneficiary Destination Invariant

    /// <summary>Kind of destination the payment mandate requires.</summary>
    public enum DestinationKind { BeneficiaryAccount = 0, Vault = 1 }

    /// <summary>Which authenticated document names the required destination.</summary>
    public enum DestinationNamingAuthority { OriginalInstruction = 0, AuthorisedAmendment = 1 }

    /// <summary>Kind of destination the payment actually landed at.</summary>
    public enum ActualDestinationKind { IntermediateLedger = 0, OmnibusAccount = 1, Vault = 2, BeneficiaryAccount = 3 }

    /// <summary>Classification of an actual destination outcome against the required destination.</summary>
    public enum DestinationOutcomeClass
    {
        /// <summary>Funds landed on an intermediate ledger or omnibus account — never final.</summary>
        IntermediateCredit = 0,

        /// <summary>Funds landed at the instructed beneficiary account — final.</summary>
        BeneficiaryCredited = 1,

        /// <summary>Funds landed at a vault the instruction or an authorised amendment named — final.</summary>
        VaultDelivered = 2,

        /// <summary>Funds landed somewhere the mandate never authorised — violation.</summary>
        DestinationViolation = 3
    }

    /// <summary>
    /// The destination a payment is required to reach, with the authenticated evidence
    /// (instruction id and/or authorised amendment id) that named it.
    /// </summary>
    public sealed record PaymentDestinationRequirement(
        DestinationKind RequiredKind,
        string DestinationId,
        string AuthenticatedInstructionId,
        string? AuthorisedAmendmentId,
        DestinationNamingAuthority DestinationNamedBy)
    {
        /// <summary>Beneficiary-account destination named by the original authenticated instruction.</summary>
        public static PaymentDestinationRequirement ForBeneficiaryAccount(
            string beneficiaryAccountId, string authenticatedInstructionId, string? authorisedAmendmentId = null)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(beneficiaryAccountId);
            ArgumentException.ThrowIfNullOrWhiteSpace(authenticatedInstructionId);
            return new(DestinationKind.BeneficiaryAccount, beneficiaryAccountId,
                authenticatedInstructionId, authorisedAmendmentId, DestinationNamingAuthority.OriginalInstruction);
        }

        /// <summary>Vault destination named by the original authenticated instruction.</summary>
        public static PaymentDestinationRequirement ForInstructedVault(string vaultId, string authenticatedInstructionId)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(vaultId);
            ArgumentException.ThrowIfNullOrWhiteSpace(authenticatedInstructionId);
            return new(DestinationKind.Vault, vaultId, authenticatedInstructionId, null, DestinationNamingAuthority.OriginalInstruction);
        }

        /// <summary>Vault destination named by an authorised amendment to the original instruction.</summary>
        public static PaymentDestinationRequirement ForAmendedVault(
            string vaultId, string authenticatedInstructionId, string authorisedAmendmentId)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(vaultId);
            ArgumentException.ThrowIfNullOrWhiteSpace(authenticatedInstructionId);
            ArgumentException.ThrowIfNullOrWhiteSpace(authorisedAmendmentId);
            return new(DestinationKind.Vault, vaultId, authenticatedInstructionId,
                authorisedAmendmentId, DestinationNamingAuthority.AuthorisedAmendment);
        }

        /// <summary>Beneficiary destination re-pointed by an authorised amendment.</summary>
        public static PaymentDestinationRequirement ForAmendedBeneficiaryAccount(
            string beneficiaryAccountId, string authenticatedInstructionId, string authorisedAmendmentId)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(beneficiaryAccountId);
            ArgumentException.ThrowIfNullOrWhiteSpace(authenticatedInstructionId);
            ArgumentException.ThrowIfNullOrWhiteSpace(authorisedAmendmentId);
            return new(DestinationKind.BeneficiaryAccount, beneficiaryAccountId,
                authenticatedInstructionId, authorisedAmendmentId, DestinationNamingAuthority.AuthorisedAmendment);
        }
    }

    /// <summary>The destination a payment actually reached.</summary>
    public sealed record ActualDestination(ActualDestinationKind Kind, string DestinationId);

    /// <summary>
    /// Result of evaluating an actual destination against the required destination.
    /// Carries the instruction/amendment evidence that authorised the required destination.
    /// </summary>
    public sealed record DestinationEvaluation(
        DestinationOutcomeClass Outcome,
        bool IsFinalDestination,
        bool IsViolation,
        bool RequiresInternalDecision,
        string Code,
        string Detail,
        string AuthenticatedInstructionId,
        string? AuthorisedAmendmentId);

    /// <summary>
    /// Evaluates actual payment destination outcomes against the mandated destination.
    /// A vault counts as a final destination ONLY when the original authenticated
    /// instruction or an authorised amendment named it.
    /// </summary>
    public static class BeneficiaryDestinationInvariant
    {
        public static DestinationEvaluation Evaluate(PaymentDestinationRequirement requirement, ActualDestination actual)
        {
            ArgumentNullException.ThrowIfNull(requirement);
            ArgumentNullException.ThrowIfNull(actual);

            var namedBy = requirement.DestinationNamedBy == DestinationNamingAuthority.OriginalInstruction
                ? $"original instruction '{requirement.AuthenticatedInstructionId}'"
                : $"authorised amendment '{requirement.AuthorisedAmendmentId}'";

            switch (actual.Kind)
            {
                case ActualDestinationKind.BeneficiaryAccount
                    when requirement.RequiredKind == DestinationKind.BeneficiaryAccount &&
                         IdsEqual(actual.DestinationId, requirement.DestinationId):
                    return new DestinationEvaluation(
                        DestinationOutcomeClass.BeneficiaryCredited, true, false, false,
                        "BENEFICIARY_CREDITED",
                        $"Beneficiary account '{actual.DestinationId}' was credited as named by {namedBy}.",
                        requirement.AuthenticatedInstructionId, requirement.AuthorisedAmendmentId);

                case ActualDestinationKind.BeneficiaryAccount:
                    return Violation(requirement, "DESTINATION_MISMATCH",
                        $"Funds reached beneficiary account '{actual.DestinationId}' but the required destination is " +
                        $"{requirement.RequiredKind} '{requirement.DestinationId}' named by {namedBy}.");

                case ActualDestinationKind.Vault
                    when requirement.RequiredKind == DestinationKind.Vault &&
                         IdsEqual(actual.DestinationId, requirement.DestinationId):
                    return new DestinationEvaluation(
                        DestinationOutcomeClass.VaultDelivered, true, false, false,
                        "INSTRUCTED_VAULT_DELIVERED",
                        $"Vault '{actual.DestinationId}' was named by {namedBy}; delivery is a final destination.",
                        requirement.AuthenticatedInstructionId, requirement.AuthorisedAmendmentId);

                case ActualDestinationKind.Vault:
                    return Violation(requirement, "UNINSTRUCTED_VAULT_DELIVERY",
                        $"Funds were delivered to vault '{actual.DestinationId}' but no authenticated instruction or " +
                        $"authorised amendment names a vault destination (required: {requirement.RequiredKind} " +
                        $"'{requirement.DestinationId}' named by {namedBy}). A vault outcome is final only when instructed.");

                case ActualDestinationKind.IntermediateLedger:
                case ActualDestinationKind.OmnibusAccount:
                    return new DestinationEvaluation(
                        DestinationOutcomeClass.IntermediateCredit, false, false, true,
                        "INTERMEDIATE_CREDIT_NOT_FINAL",
                        $"Funds landed on {actual.Kind} '{actual.DestinationId}'. An intermediate credit is never a " +
                        $"final destination; the required destination is {requirement.RequiredKind} " +
                        $"'{requirement.DestinationId}' named by {namedBy}.",
                        requirement.AuthenticatedInstructionId, requirement.AuthorisedAmendmentId);

                default:
                    return Violation(requirement, "DESTINATION_KIND_UNKNOWN",
                        $"Unrecognised actual destination kind '{actual.Kind}'.");
            }
        }

        private static DestinationEvaluation Violation(
            PaymentDestinationRequirement requirement, string code, string detail) =>
            new(DestinationOutcomeClass.DestinationViolation, false, true, true, code, detail,
                requirement.AuthenticatedInstructionId, requirement.AuthorisedAmendmentId);

        private static bool IdsEqual(string? left, string? right) =>
            string.Equals(left, right, StringComparison.OrdinalIgnoreCase);
    }

    #endregion

    #region 2. Settlement Evidence Classes — independent facts + dual-fact partial outcome

    /// <summary>
    /// Independent classes of settlement evidence. Each class is recorded as its own fact;
    /// a higher-class fact never subsumes a lower one and an absent higher class is never
    /// implied by a lower one. Mirrors <see cref="SettlementFactKind"/> at the evidence
    /// layer, adding <see cref="EndToEndCompletion"/>.
    /// </summary>
    public enum SettlementEvidenceClass
    {
        /// <summary>The transport/rail acknowledged receipt — delivery mechanics only.</summary>
        TransportAck = 0,

        /// <summary>The interbank/rail leg settled between institutions.</summary>
        RailSettlement = 1,

        /// <summary>A posting was observed on the destination institution's ledger.</summary>
        DestinationPosting = 2,

        /// <summary>
        /// Authenticated authoritative evidence that funds reached the beneficiary.
        /// Requires authentication, an authoritative issuer, and a payment
        /// identity + amount + currency match.
        /// </summary>
        BeneficiaryCredit = 3,

        /// <summary>End-to-end completion confirmed; requires a recorded beneficiary-credit fact.</summary>
        EndToEndCompletion = 4
    }

    /// <summary>Identity of a payment that evidence facts are matched against.</summary>
    public sealed record PaymentIdentity(string PaymentId, decimal Amount, string Currency, string? Uetr = null);

    /// <summary>A single independently recorded settlement-evidence fact.</summary>
    public sealed record SettlementEvidenceFact(
        string FactId,
        SettlementEvidenceClass Class,
        string PaymentId,
        decimal? Amount,
        string? Currency,
        string Issuer,
        bool Authenticated,
        bool Authoritative,
        EvidenceEnvironment Environment,
        DateTimeOffset ObservedAt,
        string PayloadHash,
        string CorrelationId);

    public sealed record EvidenceAcceptanceResult(bool Accepted, string Code, string Detail, SettlementEvidenceFact Fact)
    {
        public static EvidenceAcceptanceResult Pass(SettlementEvidenceFact fact) =>
            new(true, "FACT_RECORDED", "Evidence fact recorded as an independent fact.", fact);

        public static EvidenceAcceptanceResult Reject(SettlementEvidenceFact fact, string code, string detail) =>
            new(false, code, detail, fact);
    }

    /// <summary>
    /// Projection of all independently recorded facts for a payment. Exposes the dual-fact
    /// partial outcome: rail final / destination posted while beneficiary credit is outstanding.
    /// </summary>
    public sealed record PaymentOutcomeProjection(
        string PaymentId,
        bool TransportAcknowledged,
        bool RailSettled,
        bool DestinationPosted,
        bool BeneficiaryCredited,
        bool EndToEndComplete,
        bool PartialOutcome,
        IReadOnlyList<SettlementEvidenceClass> RecordedClasses,
        IReadOnlyList<string> Notes);

    public interface ISettlementEvidenceRegister
    {
        Task<EvidenceAcceptanceResult> RecordAsync(
            SettlementEvidenceFact fact, PaymentIdentity expected, CancellationToken cancellationToken = default);

        Task<IReadOnlyList<SettlementEvidenceFact>> GetFactsAsync(string paymentId, CancellationToken cancellationToken = default);

        Task<PaymentOutcomeProjection> ProjectAsync(string paymentId, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// In-memory settlement-evidence register core. Production deployments must
    /// back this contract with a durable store — the register is the system of
    /// record for independent facts. Use <see cref="InMemorySettlementEvidenceRegister"/>
    /// (or <see cref="PaymentTruthStores.ResolveEvidenceRegister"/>) for the
    /// production-resolved implementation.
    /// </summary>
    public sealed class MemorySettlementEvidenceRegister : ISettlementEvidenceRegister
    {
        private readonly object _gate = new();
        private readonly Dictionary<string, SettlementEvidenceFact> _facts = new(StringComparer.Ordinal);
        private readonly Dictionary<string, List<string>> _factIdsByPayment = new(StringComparer.Ordinal);

        public Task<EvidenceAcceptanceResult> RecordAsync(
            SettlementEvidenceFact fact, PaymentIdentity expected, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            ArgumentNullException.ThrowIfNull(fact);
            ArgumentNullException.ThrowIfNull(expected);

            lock (_gate)
            {
                var rejection = Validate(fact, expected);
                if (rejection is not null)
                {
                    return Task.FromResult(rejection);
                }

                if (_facts.ContainsKey(fact.FactId))
                {
                    return Task.FromResult(EvidenceAcceptanceResult.Reject(
                        fact, "DUPLICATE_FACT", $"Fact '{fact.FactId}' is already recorded."));
                }

                if (fact.Class == SettlementEvidenceClass.EndToEndCompletion &&
                    !_facts.Values.Any(existing =>
                        existing.PaymentId == fact.PaymentId && existing.Class == SettlementEvidenceClass.BeneficiaryCredit))
                {
                    return Task.FromResult(EvidenceAcceptanceResult.Reject(
                        fact, "END_TO_END_REQUIRES_BENEFICIARY_CREDIT",
                        "End-to-end completion cannot be recorded without a prior beneficiary-credit fact."));
                }

                _facts[fact.FactId] = fact;
                if (!_factIdsByPayment.TryGetValue(fact.PaymentId, out var ids))
                {
                    ids = new List<string>();
                    _factIdsByPayment[fact.PaymentId] = ids;
                }
                ids.Add(fact.FactId);
                return Task.FromResult(EvidenceAcceptanceResult.Pass(fact));
            }
        }

        public Task<IReadOnlyList<SettlementEvidenceFact>> GetFactsAsync(string paymentId, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                return Task.FromResult<IReadOnlyList<SettlementEvidenceFact>>(
                    _facts.Values.Where(f => f.PaymentId == paymentId).ToArray());
            }
        }

        public Task<PaymentOutcomeProjection> ProjectAsync(string paymentId, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                var classes = _facts.Values
                    .Where(f => f.PaymentId == paymentId)
                    .Select(f => f.Class)
                    .ToHashSet();

                var transportAck = classes.Contains(SettlementEvidenceClass.TransportAck);
                var railSettled = classes.Contains(SettlementEvidenceClass.RailSettlement);
                var destinationPosted = classes.Contains(SettlementEvidenceClass.DestinationPosting);
                var beneficiaryCredited = classes.Contains(SettlementEvidenceClass.BeneficiaryCredit);
                var endToEnd = classes.Contains(SettlementEvidenceClass.EndToEndCompletion);

                // Dual-fact exposure: rail final or destination posting observed while
                // beneficiary credit is still outstanding is a PARTIAL outcome, never "settled".
                var partial = (railSettled || destinationPosted) && !beneficiaryCredited;

                var notes = new List<string>();
                if (partial)
                {
                    notes.Add("Rail/destination leg is final but beneficiary credit is outstanding — partial outcome (dual fact).");
                }
                if (beneficiaryCredited && !endToEnd)
                {
                    notes.Add("Beneficiary credit recorded; end-to-end completion not yet independently confirmed.");
                }
                if (endToEnd)
                {
                    notes.Add("End-to-end completion confirmed.");
                }
                if (classes.Count == 0)
                {
                    notes.Add("No evidence facts recorded for this payment.");
                }

                return Task.FromResult(new PaymentOutcomeProjection(
                    paymentId, transportAck, railSettled, destinationPosted, beneficiaryCredited,
                    endToEnd, partial, classes.OrderBy(c => (int)c).ToArray(), notes));
            }
        }

        private static EvidenceAcceptanceResult? Validate(SettlementEvidenceFact fact, PaymentIdentity expected)
        {
            if (string.IsNullOrWhiteSpace(fact.FactId) || string.IsNullOrWhiteSpace(fact.PaymentId) ||
                string.IsNullOrWhiteSpace(fact.Issuer) || string.IsNullOrWhiteSpace(fact.PayloadHash))
            {
                return EvidenceAcceptanceResult.Reject(
                    fact, "EVIDENCE_INCOMPLETE", "Fact id, payment id, issuer and payload hash are required.");
            }

            if (fact.Environment != EvidenceEnvironment.PRODUCTION)
            {
                return EvidenceAcceptanceResult.Reject(
                    fact, "SIMULATION_EVIDENCE", "Simulation evidence can never be a settlement fact.");
            }

            if (!string.Equals(fact.PaymentId, expected.PaymentId, StringComparison.Ordinal))
            {
                return EvidenceAcceptanceResult.Reject(
                    fact, "PAYMENT_IDENTITY_MISMATCH", "Evidence fact payment id does not match the expected payment identity.");
            }

            if (fact.Class is SettlementEvidenceClass.BeneficiaryCredit or SettlementEvidenceClass.EndToEndCompletion)
            {
                if (!fact.Authenticated)
                {
                    return EvidenceAcceptanceResult.Reject(
                        fact, "CREDIT_EVIDENCE_NOT_AUTHENTICATED",
                        "Beneficiary-credit evidence must be authenticated.");
                }
                if (!fact.Authoritative)
                {
                    return EvidenceAcceptanceResult.Reject(
                        fact, "CREDIT_EVIDENCE_NOT_AUTHORITATIVE",
                        "Beneficiary-credit evidence must come from an authoritative source.");
                }
                if (fact.Amount != expected.Amount)
                {
                    return EvidenceAcceptanceResult.Reject(
                        fact, "CREDIT_EVIDENCE_AMOUNT_MISMATCH",
                        $"Beneficiary-credit amount {fact.Amount} does not match payment amount {expected.Amount}.");
                }
                if (!string.Equals(fact.Currency, expected.Currency, StringComparison.Ordinal))
                {
                    return EvidenceAcceptanceResult.Reject(
                        fact, "CREDIT_EVIDENCE_CURRENCY_MISMATCH",
                        "Beneficiary-credit currency does not match the payment currency.");
                }
            }

            return null;
        }

        /// <summary>
        /// Restore a previously validated fact without re-validation. Used only by
        /// the durable JSONL decorator when replaying its append-only log — every
        /// persisted fact was already accepted (and therefore validated) when it
        /// was first recorded.
        /// </summary>
        internal void RestoreFact(SettlementEvidenceFact fact)
        {
            lock (_gate)
            {
                if (_facts.ContainsKey(fact.FactId))
                {
                    return;
                }
                _facts[fact.FactId] = fact;
                if (!_factIdsByPayment.TryGetValue(fact.PaymentId, out var ids))
                {
                    ids = new List<string>();
                    _factIdsByPayment[fact.PaymentId] = ids;
                }
                ids.Add(fact.FactId);
            }
        }
    }

    /// <summary>
    /// Settlement-evidence register facade. Resolves its backing through
    /// <see cref="PaymentTruthStores.ResolveEvidenceRegister"/>: a durable JSONL
    /// store when a store directory is configured, the in-memory core otherwise
    /// (non-production only — Production without a durable path fails closed).
    /// The name is retained for source compatibility with existing consumers.
    /// </summary>
    public sealed class InMemorySettlementEvidenceRegister : ISettlementEvidenceRegister
    {
        private readonly ISettlementEvidenceRegister _inner;

        public InMemorySettlementEvidenceRegister()
            : this(PaymentTruthStores.ResolveEvidenceRegister())
        {
        }

        internal InMemorySettlementEvidenceRegister(ISettlementEvidenceRegister inner)
        {
            _inner = inner;
        }

        public Task<EvidenceAcceptanceResult> RecordAsync(
            SettlementEvidenceFact fact, PaymentIdentity expected, CancellationToken cancellationToken = default)
            => _inner.RecordAsync(fact, expected, cancellationToken);

        public Task<IReadOnlyList<SettlementEvidenceFact>> GetFactsAsync(
            string paymentId, CancellationToken cancellationToken = default)
            => _inner.GetFactsAsync(paymentId, cancellationToken);

        public Task<PaymentOutcomeProjection> ProjectAsync(
            string paymentId, CancellationToken cancellationToken = default)
            => _inner.ProjectAsync(paymentId, cancellationToken);
    }

    #endregion

    #region 3. Internal Outcome Decision Ledger — fail-closed workflow advancement

    /// <summary>
    /// Internal outcomes a workflow may propose. <see cref="BeneficiaryCredit"/> exists so
    /// it can be explicitly refused — no internal decision may mint beneficiary-credit evidence.
    /// </summary>
    public enum ProposedInternalOutcome
    {
        InternallySettled = 0,
        InternallyCredited = 1,
        InternallyFinalised = 2,
        VaultDelivered = 3,
        BeneficiaryCredit = 4
    }

    /// <summary>
    /// Request for a durable internal-outcome decision. <see cref="CandidateAuthorities"/>
    /// must resolve to exactly one authority — zero is absent authority, more than one is
    /// ambiguous; both fail closed automatically.
    /// </summary>
    public sealed record InternalOutcomeDecisionRequest(
        string PaymentId,
        string Scope,
        ProposedInternalOutcome ProposedOutcome,
        IReadOnlyList<string> CandidateAuthorities,
        string? RuleId,
        string? RuleVersion,
        string? EvidenceRef,
        string? Decider,
        string? NextAuthorisedAction);

    /// <summary>Verdict on whether a workflow leg may advance.</summary>
    public sealed record AdvancementVerdict(
        bool Allowed,
        bool ReconciliationPermitted,
        string Code,
        string Detail,
        string? DecisionId)
    {
        public static AdvancementVerdict Deny(string code, string detail) =>
            new(false, true, code, detail, null);
    }

    public interface IInternalOutcomeDecisionLedger
    {
        Task<PaymentTruthDecisionRecord> DecideAsync(
            InternalOutcomeDecisionRequest request, CancellationToken cancellationToken = default);

        Task<AdvancementVerdict> AuthorizeAdvancementAsync(
            string paymentId, string scope, string requestedAction, CancellationToken cancellationToken = default);

        Task<IReadOnlyList<PaymentTruthDecisionRecord>> GetDecisionsAsync(
            string paymentId, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// In-memory internal outcome decision ledger. Every decision is a durable
    /// <see cref="PaymentTruthDecisionRecord"/>: before any "internally settled / credited /
    /// finalised" or vault outcome may advance a workflow, a decision must exist. Absent,
    /// conflicting or ambiguous authority produces an automatic FailClosed record; safe
    /// reconciliation is always permitted (<see cref="PaymentTruthDecisionRecord.ReconciliationPermitted"/>).
    /// Acceptance unlocks only the named next leg. Production deployments must back this
    /// contract with a durable store.
    /// </summary>
    public sealed class MemoryInternalOutcomeDecisionLedger : IInternalOutcomeDecisionLedger
    {
        private readonly object _gate = new();
        private readonly List<PaymentTruthDecisionRecord> _records = new();
        private readonly TimeProvider _time;

        public MemoryInternalOutcomeDecisionLedger(TimeProvider? timeProvider = null)
        {
            _time = timeProvider ?? TimeProvider.System;
        }

        public Task<PaymentTruthDecisionRecord> DecideAsync(
            InternalOutcomeDecisionRequest request, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            ArgumentNullException.ThrowIfNull(request);
            ArgumentException.ThrowIfNullOrWhiteSpace(request.PaymentId);
            ArgumentException.ThrowIfNullOrWhiteSpace(request.Scope);

            lock (_gate)
            {
                var existing = _records.Where(r =>
                    r.PaymentIdentity == request.PaymentId && r.Scope == request.Scope).ToArray();

                // Idempotent replay: an identical-shape decision already recorded returns itself.
                var identical = existing.FirstOrDefault(r =>
                    r.RuleId == (request.RuleId ?? string.Empty) &&
                    r.RuleVersion == (request.RuleVersion ?? string.Empty) &&
                    r.EvidenceRef == (request.EvidenceRef ?? string.Empty) &&
                    r.NextAuthorisedAction == (request.NextAuthorisedAction ?? string.Empty));
                if (identical is not null)
                {
                    return Task.FromResult(identical);
                }

                // Conflicting authority: a decision already exists for this scope with a
                // different rule, outcome or next leg — the new request fails closed rather
                // than overriding the durable record.
                if (existing.Length > 0)
                {
                    return Task.FromResult(Append(request, PaymentTruthDecision.FailClosed,
                        "AUTHORITY_CONFLICTING",
                        $"A decision already exists for scope '{request.Scope}' with a different rule, outcome or " +
                        "next authorised action. Conflicting authority fails closed."));
                }

                if (request.ProposedOutcome == ProposedInternalOutcome.BeneficiaryCredit)
                {
                    return Task.FromResult(Append(request, PaymentTruthDecision.FailClosed,
                        "INTERNAL_DECISION_CANNOT_MINT_BENEFICIARY_CREDIT",
                        "No internal decision may promote an internal credit to beneficiary-credit evidence."));
                }

                var authorityCount = request.CandidateAuthorities?.Count ?? 0;
                if (authorityCount == 0)
                {
                    return Task.FromResult(Append(request, PaymentTruthDecision.FailClosed,
                        "AUTHORITY_ABSENT", "No authority was offered for this outcome. Absent authority fails closed."));
                }
                if (authorityCount > 1)
                {
                    return Task.FromResult(Append(request, PaymentTruthDecision.FailClosed,
                        "AUTHORITY_AMBIGUOUS",
                        $"{authorityCount} candidate authorities were offered; authority must resolve to exactly one. " +
                        "Ambiguous authority fails closed."));
                }

                if (string.IsNullOrWhiteSpace(request.RuleId) || string.IsNullOrWhiteSpace(request.RuleVersion) ||
                    string.IsNullOrWhiteSpace(request.EvidenceRef) || string.IsNullOrWhiteSpace(request.Decider))
                {
                    return Task.FromResult(Append(request, PaymentTruthDecision.FailClosed,
                        "AUTHORITY_INCOMPLETE",
                        "RuleId, RuleVersion, EvidenceRef and Decider are all required for an accepting decision."));
                }

                if (string.IsNullOrWhiteSpace(request.NextAuthorisedAction))
                {
                    return Task.FromResult(Append(request, PaymentTruthDecision.FailClosed,
                        "NEXT_LEG_UNNAMED",
                        "An accepting decision must name exactly one next authorised action; " +
                        "acceptance unlocks only the named next leg."));
                }

                return Task.FromResult(Append(request, PaymentTruthDecision.AcceptForPurpose,
                    "ACCEPTED_FOR_PURPOSE",
                    $"Outcome accepted for scope '{request.Scope}'; only next leg '{request.NextAuthorisedAction}' is unlocked."));
            }
        }

        public Task<AdvancementVerdict> AuthorizeAdvancementAsync(
            string paymentId, string scope, string requestedAction, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                var decision = _records
                    .Where(r => r.PaymentIdentity == paymentId && r.Scope == scope)
                    .OrderByDescending(r => r.DecidedAt)
                    .FirstOrDefault();

                if (decision is null)
                {
                    return Task.FromResult(AdvancementVerdict.Deny(
                        "NO_DECISION_FAIL_CLOSED",
                        $"No durable decision exists for payment '{paymentId}' scope '{scope}'. " +
                        "Internal or vault outcomes cannot advance a workflow without one."));
                }

                if (decision.Decision == PaymentTruthDecision.FailClosed)
                {
                    return Task.FromResult(new AdvancementVerdict(false, true,
                        string.IsNullOrWhiteSpace(decision.Code) ? "DECISION_FAIL_CLOSED" : decision.Code,
                        $"Durable decision '{decision.DecisionRecordId}' is FailClosed: {decision.Reason}",
                        decision.DecisionRecordId));
                }

                if (!string.Equals(decision.NextAuthorisedAction, requestedAction, StringComparison.Ordinal))
                {
                    return Task.FromResult(new AdvancementVerdict(false, true,
                        "ACTION_OUTSIDE_ACCEPTED_SCOPE",
                        $"Decision '{decision.DecisionRecordId}' accepted scope '{scope}' only for next leg " +
                        $"'{decision.NextAuthorisedAction}', not '{requestedAction}'.",
                        decision.DecisionRecordId));
                }

                return Task.FromResult(new AdvancementVerdict(true, true, "ADVANCEMENT_AUTHORISED",
                    $"Decision '{decision.DecisionRecordId}' authorises next leg '{requestedAction}'.",
                    decision.DecisionRecordId));
            }
        }

        public Task<IReadOnlyList<PaymentTruthDecisionRecord>> GetDecisionsAsync(
            string paymentId, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                return Task.FromResult<IReadOnlyList<PaymentTruthDecisionRecord>>(
                    _records.Where(r => r.PaymentIdentity == paymentId).ToArray());
            }
        }

        private PaymentTruthDecisionRecord Append(
            InternalOutcomeDecisionRequest request, PaymentTruthDecision decision, string code, string reason)
        {
            var record = new PaymentTruthDecisionRecord
            {
                Decision = decision,
                Scope = request.Scope,
                PaymentIdentity = request.PaymentId,
                RuleId = request.RuleId ?? string.Empty,
                RuleVersion = request.RuleVersion ?? string.Empty,
                EvidenceRef = request.EvidenceRef ?? string.Empty,
                Decider = request.Decider ?? string.Empty,
                NextAuthorisedAction = request.NextAuthorisedAction ?? string.Empty,
                Reason = reason,
                Code = code,
                ReconciliationPermitted = true,
                DecidedAt = _time.GetUtcNow().UtcDateTime
            };
            _records.Add(record);
            return record;
        }

        /// <summary>
        /// Restore a previously produced decision record without re-running the
        /// decision logic. Used only by the durable JSONL decorator when replaying
        /// its append-only log.
        /// </summary>
        internal void RestoreDecision(PaymentTruthDecisionRecord record)
        {
            lock (_gate)
            {
                if (_records.Any(r => r.DecisionRecordId == record.DecisionRecordId))
                {
                    return;
                }
                _records.Add(record);
            }
        }
    }

    /// <summary>
    /// Internal-outcome decision ledger facade. Resolves its backing through
    /// <see cref="PaymentTruthStores.ResolveDecisionLedger"/>: a durable JSONL
    /// store when a store directory is configured, the in-memory core otherwise
    /// (non-production only — Production without a durable path fails closed).
    /// The name is retained for source compatibility with existing consumers.
    /// </summary>
    public sealed class InMemoryInternalOutcomeDecisionLedger : IInternalOutcomeDecisionLedger
    {
        private readonly IInternalOutcomeDecisionLedger _inner;

        public InMemoryInternalOutcomeDecisionLedger(TimeProvider? timeProvider = null)
            : this(PaymentTruthStores.ResolveDecisionLedger(timeProvider))
        {
        }

        internal InMemoryInternalOutcomeDecisionLedger(IInternalOutcomeDecisionLedger inner)
        {
            _inner = inner;
        }

        public Task<PaymentTruthDecisionRecord> DecideAsync(
            InternalOutcomeDecisionRequest request, CancellationToken cancellationToken = default)
            => _inner.DecideAsync(request, cancellationToken);

        public Task<AdvancementVerdict> AuthorizeAdvancementAsync(
            string paymentId, string scope, string requestedAction, CancellationToken cancellationToken = default)
            => _inner.AuthorizeAdvancementAsync(paymentId, scope, requestedAction, cancellationToken);

        public Task<IReadOnlyList<PaymentTruthDecisionRecord>> GetDecisionsAsync(
            string paymentId, CancellationToken cancellationToken = default)
            => _inner.GetDecisionsAsync(paymentId, cancellationToken);
    }

    #endregion

    #region 4. Atomicity Guard — commit conditions, leg persistence, partial/indeterminate exposure

    /// <summary>
    /// Per-leg state for an atomic operation. Committed, Finalised and Reversed may only be
    /// entered with evidence. Indeterminate is exposed, never silently resolved.
    /// </summary>
    public enum AtomicLegState
    {
        NotStarted = 0,
        Prepared = 1,
        Submitted = 2,
        Acknowledged = 3,
        Committed = 4,
        Finalised = 5,
        Reversed = 6,
        Failed = 100,
        Indeterminate = 101
    }

    public sealed record AtomicLegPlan(string LegId, string Name, bool Irreversible);

    public sealed record AtomicOperationPlan(string OperationId, string PaymentId, IReadOnlyList<AtomicLegPlan> Legs);

    public sealed record AtomicLegRecord(
        string LegId,
        string Name,
        bool Irreversible,
        AtomicLegState State,
        string? EvidenceRef,
        DateTimeOffset UpdatedAt,
        string? LastRejection);

    public enum AtomicCommitStatus { Pending = 0, Committed = 1, PartiallyCommitted = 2, Indeterminate = 3, Failed = 4 }

    /// <summary>
    /// Exposure of an atomic operation's truth: what committed, what is partial, what is
    /// indeterminate, and whether recovery coordination is required. Finality is claimable
    /// only when every leg is finalised on evidence.
    /// </summary>
    public sealed record AtomicOperationOutcome(
        string OperationId,
        string PaymentId,
        AtomicCommitStatus Status,
        bool Committed,
        bool PartialOutcome,
        bool Indeterminate,
        bool RequiresRecoveryCoordination,
        bool FinalityClaimable,
        IReadOnlyList<AtomicLegRecord> Legs,
        IReadOnlyList<string> Notes);

    public sealed record LegTransitionResult(bool Accepted, string Code, string Detail, AtomicLegRecord? Leg)
    {
        public static LegTransitionResult Reject(string code, string detail, AtomicLegRecord? leg) =>
            new(false, code, detail, leg);
    }

    public interface IAtomicityGuard
    {
        Task RegisterOperationAsync(AtomicOperationPlan plan, CancellationToken cancellationToken = default);

        Task<LegTransitionResult> RecordLegStateAsync(
            string operationId, string legId, AtomicLegState state, string? evidenceRef = null,
            CancellationToken cancellationToken = default);

        Task<AtomicOperationOutcome> EvaluateAsync(string operationId, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// In-memory atomicity guard. Irreversible external legs are persisted individually so
    /// a partial or indeterminate outcome can always be reconstructed for recovery
    /// coordination. No rollback, reversal or finality may be claimed without evidence.
    /// </summary>
    public sealed class MemoryAtomicityGuard : IAtomicityGuard
    {
        private readonly object _gate = new();
        private readonly Dictionary<string, AtomicOperationState> _operations = new(StringComparer.Ordinal);
        private readonly TimeProvider _time;

        public MemoryAtomicityGuard(TimeProvider? timeProvider = null)
        {
            _time = timeProvider ?? TimeProvider.System;
        }

        public Task RegisterOperationAsync(AtomicOperationPlan plan, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            ArgumentNullException.ThrowIfNull(plan);
            ArgumentException.ThrowIfNullOrWhiteSpace(plan.OperationId);
            ArgumentException.ThrowIfNullOrWhiteSpace(plan.PaymentId);
            if (plan.Legs is null || plan.Legs.Count == 0)
            {
                throw new ArgumentException("An atomic operation requires at least one leg.", nameof(plan));
            }

            lock (_gate)
            {
                if (_operations.ContainsKey(plan.OperationId))
                {
                    throw new InvalidOperationException($"Atomic operation '{plan.OperationId}' is already registered.");
                }

                var legs = plan.Legs.ToDictionary(
                    leg => leg.LegId,
                    leg => new AtomicLegRecord(leg.LegId, leg.Name, leg.Irreversible,
                        AtomicLegState.NotStarted, null, _time.GetUtcNow(), null),
                    StringComparer.Ordinal);
                _operations[plan.OperationId] = new AtomicOperationState(plan.PaymentId, legs);
            }
            return Task.CompletedTask;
        }

        public Task<LegTransitionResult> RecordLegStateAsync(
            string operationId, string legId, AtomicLegState state, string? evidenceRef = null,
            CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                if (!_operations.TryGetValue(operationId, out var operation))
                {
                    return Task.FromResult(LegTransitionResult.Reject(
                        "OPERATION_UNKNOWN", $"Atomic operation '{operationId}' is not registered.", null));
                }
                if (!operation.Legs.TryGetValue(legId, out var leg))
                {
                    return Task.FromResult(LegTransitionResult.Reject(
                        "LEG_UNKNOWN", $"Leg '{legId}' is not part of operation '{operationId}'.", null));
                }

                var rejection = ValidateTransition(leg, state, evidenceRef);
                if (rejection is not null)
                {
                    var rejected = leg with { LastRejection = rejection.Detail, UpdatedAt = _time.GetUtcNow() };
                    operation.Legs[legId] = rejected;
                    return Task.FromResult(rejection with { Leg = rejected });
                }

                var updated = leg with { State = state, EvidenceRef = evidenceRef ?? leg.EvidenceRef, UpdatedAt = _time.GetUtcNow() };
                operation.Legs[legId] = updated;
                return Task.FromResult(new LegTransitionResult(true, "LEG_STATE_RECORDED",
                    $"Leg '{legId}' persisted at state {state}.", updated));
            }
        }

        public Task<AtomicOperationOutcome> EvaluateAsync(string operationId, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                if (!_operations.TryGetValue(operationId, out var operation))
                {
                    throw new InvalidOperationException($"Atomic operation '{operationId}' is not registered.");
                }

                var legs = operation.Legs.Values.OrderBy(l => l.LegId, StringComparer.Ordinal).ToArray();
                var notes = new List<string>();

                var indeterminate = legs.Any(l => l.State == AtomicLegState.Indeterminate);
                var committed = legs.Count(l => l.State is AtomicLegState.Committed or AtomicLegState.Finalised);
                var failed = legs.Count(l => l.State == AtomicLegState.Failed);
                var reversed = legs.Count(l => l.State == AtomicLegState.Reversed);
                var allFinal = legs.All(l => l.State == AtomicLegState.Finalised && l.EvidenceRef is not null);
                var allCommitted = legs.All(l =>
                    l.State is AtomicLegState.Committed or AtomicLegState.Finalised or AtomicLegState.Reversed);

                AtomicCommitStatus status;
                if (indeterminate)
                {
                    status = AtomicCommitStatus.Indeterminate;
                    notes.Add("At least one leg is indeterminate — the outcome cannot be claimed either way without evidence.");
                }
                else if (failed == legs.Length)
                {
                    status = AtomicCommitStatus.Failed;
                    notes.Add("All legs failed before commit; nothing landed externally.");
                }
                else if (allFinal || allCommitted)
                {
                    status = AtomicCommitStatus.Committed;
                }
                else if (committed > 0 || reversed > 0 || failed > 0)
                {
                    status = AtomicCommitStatus.PartiallyCommitted;
                    notes.Add($"{committed} of {legs.Length} legs committed, {failed} failed, {reversed} reversed — partial outcome exposed.");
                }
                else
                {
                    status = AtomicCommitStatus.Pending;
                }

                // Irreversible legs that committed while siblings failed or are indeterminate
                // cannot be rolled back silently — they require coordinated recovery.
                var strandedIrreversible = legs.Any(l =>
                    l.Irreversible && (l.State == AtomicLegState.Committed || l.State == AtomicLegState.Finalised));
                var requiresRecovery = indeterminate ||
                    (status == AtomicCommitStatus.PartiallyCommitted && strandedIrreversible);
                if (requiresRecovery && !indeterminate)
                {
                    notes.Add("Irreversible external legs committed while the operation did not — recovery coordination required; no automatic reversal is claimed.");
                }

                return Task.FromResult(new AtomicOperationOutcome(
                    operationId, operation.PaymentId, status,
                    Committed: status == AtomicCommitStatus.Committed,
                    PartialOutcome: status == AtomicCommitStatus.PartiallyCommitted,
                    Indeterminate: status == AtomicCommitStatus.Indeterminate,
                    RequiresRecoveryCoordination: requiresRecovery,
                    FinalityClaimable: allFinal && status == AtomicCommitStatus.Committed,
                    legs, notes));
            }
        }

        private static LegTransitionResult? ValidateTransition(AtomicLegRecord leg, AtomicLegState target, string? evidenceRef)
        {
            // Evidence is mandatory for any state that claims an external, irreversible fact.
            if (target is AtomicLegState.Committed or AtomicLegState.Finalised or AtomicLegState.Reversed &&
                string.IsNullOrWhiteSpace(evidenceRef) && string.IsNullOrWhiteSpace(leg.EvidenceRef))
            {
                return LegTransitionResult.Reject("LEG_EVIDENCE_REQUIRED",
                    $"State {target} cannot be claimed without evidence; no rollback, reversal or finality may be asserted unproven.", leg);
            }

            var allowed = leg.State switch
            {
                AtomicLegState.NotStarted => target is AtomicLegState.Prepared or AtomicLegState.Submitted
                    or AtomicLegState.Failed or AtomicLegState.Indeterminate,
                AtomicLegState.Prepared => target is AtomicLegState.Submitted or AtomicLegState.Failed or AtomicLegState.Indeterminate,
                AtomicLegState.Submitted => target is AtomicLegState.Acknowledged or AtomicLegState.Failed or AtomicLegState.Indeterminate,
                AtomicLegState.Acknowledged => target is AtomicLegState.Committed or AtomicLegState.Failed or AtomicLegState.Indeterminate,
                AtomicLegState.Committed => target is AtomicLegState.Finalised or AtomicLegState.Reversed,
                AtomicLegState.Indeterminate => target is AtomicLegState.Committed or AtomicLegState.Finalised
                    or AtomicLegState.Reversed or AtomicLegState.Failed,
                AtomicLegState.Finalised or AtomicLegState.Reversed or AtomicLegState.Failed => false,
                _ => false
            };

            if (!allowed)
            {
                return LegTransitionResult.Reject("LEG_TRANSITION_INVALID",
                    $"Leg '{leg.LegId}' cannot transition {leg.State} → {target}.", leg);
            }
            return null;
        }

        private sealed class AtomicOperationState
        {
            public AtomicOperationState(string paymentId, Dictionary<string, AtomicLegRecord> legs)
            {
                PaymentId = paymentId;
                Legs = legs;
            }

            public string PaymentId { get; }
            public Dictionary<string, AtomicLegRecord> Legs { get; }
        }
    }

    /// <summary>
    /// Atomicity guard facade. Resolves its backing through
    /// <see cref="PaymentTruthStores.ResolveAtomicityGuard"/>: a durable JSONL
    /// event store when a store directory is configured, the in-memory core
    /// otherwise (non-production only — Production without a durable path fails
    /// closed). The name is retained for source compatibility.
    /// </summary>
    public sealed class InMemoryAtomicityGuard : IAtomicityGuard
    {
        private readonly IAtomicityGuard _inner;

        public InMemoryAtomicityGuard(TimeProvider? timeProvider = null)
            : this(PaymentTruthStores.ResolveAtomicityGuard(timeProvider))
        {
        }

        internal InMemoryAtomicityGuard(IAtomicityGuard inner)
        {
            _inner = inner;
        }

        public Task RegisterOperationAsync(AtomicOperationPlan plan, CancellationToken cancellationToken = default)
            => _inner.RegisterOperationAsync(plan, cancellationToken);

        public Task<LegTransitionResult> RecordLegStateAsync(
            string operationId, string legId, AtomicLegState state, string? evidenceRef = null,
            CancellationToken cancellationToken = default)
            => _inner.RecordLegStateAsync(operationId, legId, state, evidenceRef, cancellationToken);

        public Task<AtomicOperationOutcome> EvaluateAsync(string operationId, CancellationToken cancellationToken = default)
            => _inner.EvaluateAsync(operationId, cancellationToken);
    }

    #endregion

    #region 5. Duplicate Execution Guard — payment-identity dedupe (paymentId + instructionHash)

    /// <summary>
    /// Payment-execution identity. The same paymentId + instructionHash may execute at most
    /// once; a changed instruction (new hash) is a different execution, not a retry.
    /// </summary>
    public sealed record PaymentExecutionIdentity(string PaymentId, string InstructionHash)
    {
        public string Key => $"{PaymentId}::{InstructionHash}";
    }

    public enum PaymentExecutionStatus { InFlight = 0, Completed = 1, Failed = 2, Indeterminate = 3, Abandoned = 4 }

    /// <summary>How an indeterminate execution was resolved by evidence.</summary>
    public enum IndeterminateResolution { ConfirmedExecuted = 0, ConfirmedNotExecuted = 1 }

    public sealed record ExecutionGateResult(
        bool Granted,
        string Code,
        string Detail,
        string? ExecutionId,
        long FencingToken)
    {
        public static ExecutionGateResult Deny(string code, string detail, string? executionId, long fencingToken) =>
            new(false, code, detail, executionId, fencingToken);
    }

    public interface IDuplicateExecutionGuard
    {
        Task<ExecutionGateResult> TryBeginAsync(
            PaymentExecutionIdentity identity, string executionId, string agentId, CancellationToken cancellationToken = default);

        Task<bool> MarkCompletedAsync(string executionId, string evidenceRef, CancellationToken cancellationToken = default);

        Task<bool> MarkFailedAsync(string executionId, CancellationToken cancellationToken = default);

        Task<bool> MarkIndeterminateAsync(string executionId, CancellationToken cancellationToken = default);

        Task<bool> ResolveIndeterminateAsync(
            string executionId, IndeterminateResolution resolution, string evidenceRef, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// In-memory duplicate-execution guard — the paymentId + instructionHash companion to
    /// <see cref="ISettlementExecutionGuard"/> (which dedupes on a flat identity string).
    /// Blocks a second execution across retries, concurrent agents, delayed callbacks and
    /// failover. An indeterminate execution (e.g. an ambiguous timeout after submit) blocks
    /// re-submission until resolved with evidence — the guard never permits a double submit.
    /// </summary>
    public sealed class MemoryDuplicateExecutionGuard : IDuplicateExecutionGuard
    {
        private readonly object _gate = new();
        private readonly Dictionary<string, ExecutionRecord> _byIdentity = new(StringComparer.Ordinal);
        private readonly Dictionary<string, ExecutionRecord> _byExecutionId = new(StringComparer.Ordinal);
        private long _fence;
        private readonly TimeProvider _time;

        public MemoryDuplicateExecutionGuard(TimeProvider? timeProvider = null)
        {
            _time = timeProvider ?? TimeProvider.System;
        }

        public Task<ExecutionGateResult> TryBeginAsync(
            PaymentExecutionIdentity identity, string executionId, string agentId, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            ArgumentNullException.ThrowIfNull(identity);
            ArgumentException.ThrowIfNullOrWhiteSpace(executionId);

            lock (_gate)
            {
                if (!_byIdentity.TryGetValue(identity.Key, out var existing))
                {
                    var record = new ExecutionRecord(identity, executionId, agentId,
                        PaymentExecutionStatus.InFlight, ++_fence, _time.GetUtcNow());
                    _byIdentity[identity.Key] = record;
                    _byExecutionId[executionId] = record;
                    return Task.FromResult(new ExecutionGateResult(true, "EXECUTION_GRANTED",
                        "First execution for this payment identity.", executionId, record.FencingToken));
                }

                return existing.Status switch
                {
                    PaymentExecutionStatus.Completed => Task.FromResult(ExecutionGateResult.Deny(
                        "DUPLICATE_COMPLETED",
                        $"Payment identity '{identity.Key}' already executed under '{existing.ExecutionId}'.",
                        existing.ExecutionId, existing.FencingToken)),

                    PaymentExecutionStatus.InFlight => Task.FromResult(ExecutionGateResult.Deny(
                        "DUPLICATE_IN_FLIGHT",
                        $"Payment identity '{identity.Key}' is already executing under '{existing.ExecutionId}' " +
                        "(retry, concurrent agent, delayed callback or failover). No second submission is permitted.",
                        existing.ExecutionId, existing.FencingToken)),

                    PaymentExecutionStatus.Indeterminate => Task.FromResult(ExecutionGateResult.Deny(
                        "INDETERMINATE_RESUBMISSION_BLOCKED",
                        $"Execution '{existing.ExecutionId}' ended indeterminate (e.g. ambiguous timeout). " +
                        "Re-submission is blocked until it is resolved with evidence.",
                        existing.ExecutionId, existing.FencingToken)),

                    // Failed or Abandoned: a fresh executionId may begin; the same executionId is a replay.
                    _ => existing.ExecutionId == executionId
                        ? Task.FromResult(ExecutionGateResult.Deny(
                            "EXECUTION_ID_REPLAYED",
                            $"Execution id '{executionId}' was already consumed for identity '{identity.Key}'.",
                            existing.ExecutionId, existing.FencingToken))
                        : Task.FromResult(GrantNewAttempt(identity, executionId, agentId, existing))
                };
            }
        }

        public Task<bool> MarkCompletedAsync(string executionId, string evidenceRef, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                // No completion/finality may be claimed without evidence.
                if (string.IsNullOrWhiteSpace(evidenceRef) ||
                    !_byExecutionId.TryGetValue(executionId, out var record) ||
                    record.Status is not (PaymentExecutionStatus.InFlight or PaymentExecutionStatus.Indeterminate))
                {
                    return Task.FromResult(false);
                }

                record.Status = PaymentExecutionStatus.Completed;
                record.EvidenceRef = evidenceRef;
                record.UpdatedAt = _time.GetUtcNow();
                return Task.FromResult(true);
            }
        }

        public Task<bool> MarkFailedAsync(string executionId, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                if (!_byExecutionId.TryGetValue(executionId, out var record) ||
                    record.Status != PaymentExecutionStatus.InFlight)
                {
                    return Task.FromResult(false);
                }

                record.Status = PaymentExecutionStatus.Failed;
                record.UpdatedAt = _time.GetUtcNow();
                return Task.FromResult(true);
            }
        }

        public Task<bool> MarkIndeterminateAsync(string executionId, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                if (!_byExecutionId.TryGetValue(executionId, out var record) ||
                    record.Status != PaymentExecutionStatus.InFlight)
                {
                    return Task.FromResult(false);
                }

                record.Status = PaymentExecutionStatus.Indeterminate;
                record.UpdatedAt = _time.GetUtcNow();
                return Task.FromResult(true);
            }
        }

        public Task<bool> ResolveIndeterminateAsync(
            string executionId, IndeterminateResolution resolution, string evidenceRef, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            lock (_gate)
            {
                if (string.IsNullOrWhiteSpace(evidenceRef) ||
                    !_byExecutionId.TryGetValue(executionId, out var record) ||
                    record.Status != PaymentExecutionStatus.Indeterminate)
                {
                    return Task.FromResult(false);
                }

                record.Status = resolution == IndeterminateResolution.ConfirmedExecuted
                    ? PaymentExecutionStatus.Completed
                    : PaymentExecutionStatus.Abandoned;
                record.EvidenceRef = evidenceRef;
                record.UpdatedAt = _time.GetUtcNow();
                return Task.FromResult(true);
            }
        }

        private ExecutionGateResult GrantNewAttempt(
            PaymentExecutionIdentity identity, string executionId, string agentId, ExecutionRecord previous)
        {
            var record = new ExecutionRecord(identity, executionId, agentId,
                PaymentExecutionStatus.InFlight, ++_fence, _time.GetUtcNow());
            _byIdentity[identity.Key] = record;
            _byExecutionId[executionId] = record;
            return new ExecutionGateResult(true, "EXECUTION_GRANTED",
                $"Prior execution '{previous.ExecutionId}' ended {previous.Status}; new execution permitted.",
                executionId, record.FencingToken);
        }

        private sealed class ExecutionRecord
        {
            public ExecutionRecord(
                PaymentExecutionIdentity identity, string executionId, string agentId,
                PaymentExecutionStatus status, long fencingToken, DateTimeOffset createdAt)
            {
                Identity = identity;
                ExecutionId = executionId;
                AgentId = agentId;
                Status = status;
                FencingToken = fencingToken;
                CreatedAt = createdAt;
                UpdatedAt = createdAt;
            }

            public PaymentExecutionIdentity Identity { get; }
            public string ExecutionId { get; }
            public string AgentId { get; }
            public PaymentExecutionStatus Status { get; set; }
            public long FencingToken { get; }
            public string? EvidenceRef { get; set; }
            public DateTimeOffset CreatedAt { get; }
            public DateTimeOffset UpdatedAt { get; set; }
        }
    }

    /// <summary>
    /// Duplicate-execution guard facade. Resolves its backing through
    /// <see cref="PaymentTruthStores.ResolveDuplicateExecutionGuard"/>: a durable
    /// JSONL event store when a store directory is configured, the in-memory
    /// core otherwise (non-production only — Production without a durable path
    /// fails closed). The name is retained for source compatibility with all
    /// existing consumers (Sentinel.Core, KoreOps.PNR.Module, RTGSConnector.Module,
    /// MessagingRail.Adapters.Module, KoreSettlement.Module, PaymentFinality.Module).
    /// </summary>
    public sealed class InMemoryDuplicateExecutionGuard : IDuplicateExecutionGuard
    {
        private readonly IDuplicateExecutionGuard _inner;

        public InMemoryDuplicateExecutionGuard(TimeProvider? timeProvider = null)
            : this(PaymentTruthStores.ResolveDuplicateExecutionGuard(timeProvider))
        {
        }

        internal InMemoryDuplicateExecutionGuard(IDuplicateExecutionGuard inner)
        {
            _inner = inner;
        }

        public Task<ExecutionGateResult> TryBeginAsync(
            PaymentExecutionIdentity identity, string executionId, string agentId,
            CancellationToken cancellationToken = default)
            => _inner.TryBeginAsync(identity, executionId, agentId, cancellationToken);

        public Task<bool> MarkCompletedAsync(string executionId, string evidenceRef, CancellationToken cancellationToken = default)
            => _inner.MarkCompletedAsync(executionId, evidenceRef, cancellationToken);

        public Task<bool> MarkFailedAsync(string executionId, CancellationToken cancellationToken = default)
            => _inner.MarkFailedAsync(executionId, cancellationToken);

        public Task<bool> MarkIndeterminateAsync(string executionId, CancellationToken cancellationToken = default)
            => _inner.MarkIndeterminateAsync(executionId, cancellationToken);

        public Task<bool> ResolveIndeterminateAsync(
            string executionId, IndeterminateResolution resolution, string evidenceRef,
            CancellationToken cancellationToken = default)
            => _inner.ResolveIndeterminateAsync(executionId, resolution, evidenceRef, cancellationToken);
    }

    #endregion
}
