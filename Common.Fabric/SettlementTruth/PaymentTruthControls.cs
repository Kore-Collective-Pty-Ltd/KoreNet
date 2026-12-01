using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// PAYMENT TRUTH CONTROLS (TRUTH-ADOPT wiring)
    ///
    /// Shared controls every payment/settlement module must honor before it may claim
    /// "internally settled / credited / finalised / completed" or deliver to a vault.
    ///
    /// Contract (settlement-truth directive):
    /// 1. Any completion claim requires a <see cref="PaymentTruthDecisionRecord"/>:
    ///    { decision: FailClosed | AcceptForPurpose, scope, ruleId+version, evidenceRef,
    ///      decider, nextAuthorisedAction }. An absent or ambiguous record FAILS CLOSED
    ///    on the completion claim and reconciliation continues.
    /// 2. Internal/vault delivery is never promoted to beneficiary credit unless the
    ///    instruction or amendment explicitly named that vault.
    /// 3. Beneficiary identity is preserved through hops/adapters/retries/alternate
    ///    routes — mutation of beneficiary account fields after instruction
    ///    authentication is rejected.
    /// 4. TransportAck, RailSettlement, DestinationPosting and BeneficiaryCredit are
    ///    recorded as SEPARATE facts; partial outcomes (e.g. rail final + credit
    ///    outstanding) are first-class results.
    /// 5. Idempotency: no second execution for the same payment identity across
    ///    retries, callbacks, or failover.
    /// </summary>

    /// <summary>Terminal decision values. Anything that is not AcceptForPurpose is fail-closed.</summary>
    public enum PaymentTruthDecision
    {
        /// <summary>Refuse the completion claim; keep the payment open and reconciling.</summary>
        FailClosed = 0,
        /// <summary>Claim is accepted strictly for the recorded scope — not as general finality.</summary>
        AcceptForPurpose = 1
    }

    /// <summary>The four settlement facts that must never be collapsed into a single "done".</summary>
    public enum SettlementFactKind
    {
        /// <summary>The rail/transport acknowledged receipt. Not settlement.</summary>
        TransportAck = 0,
        /// <summary>The settlement rail reported interbank/rail finality. Not beneficiary credit.</summary>
        RailSettlement = 1,
        /// <summary>Funds were posted at the destination (vault, nostro, suspense). Not beneficiary credit.</summary>
        DestinationPosting = 2,
        /// <summary>The named beneficiary account was credited. The only fact that supports a credit claim.</summary>
        BeneficiaryCredit = 3,
        /// <summary>Funds reached an internal vault. Only counts as credit when the instruction named that vault.</summary>
        InternalVaultDelivery = 4,
        /// <summary>Full end-to-end completion independently confirmed. Requires a recorded BeneficiaryCredit fact.</summary>
        EndToEndCompletion = 5
    }

    /// <summary>A single recorded settlement fact. Facts are append-only evidence.</summary>
    public sealed class SettlementFact
    {
        public string FactId { get; set; } = $"FACT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public SettlementFactKind Kind { get; set; }
        /// <summary>Payment identity this fact belongs to (KoreId / UETR / settlement id).</summary>
        public string PaymentIdentity { get; set; } = string.Empty;
        /// <summary>Pointer to the underlying evidence (bank ref, tx hash, proof id, artifact hash).</summary>
        public string EvidenceRef { get; set; } = string.Empty;
        /// <summary>Which component observed the fact.</summary>
        public string Source { get; set; } = string.Empty;
        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
        public string Detail { get; set; } = string.Empty;
    }

    /// <summary>
    /// The decision record required before any completion claim. A record is only
    /// authoritative when every field is populated, the decision is explicit, and the
    /// scope matches the claim being made.
    /// </summary>
    public sealed class PaymentTruthDecisionRecord
    {
        public string DecisionRecordId { get; set; } = $"PDR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public PaymentTruthDecision Decision { get; set; } = PaymentTruthDecision.FailClosed;
        /// <summary>What the decision covers, e.g. "CompletionClaim", "BeneficiaryCredit", "InternalVaultDelivery".</summary>
        public string Scope { get; set; } = string.Empty;
        public string RuleId { get; set; } = string.Empty;
        public string RuleVersion { get; set; } = string.Empty;
        /// <summary>Evidence the decision rests on (fact id, proof id, artifact ref). Required for AcceptForPurpose.</summary>
        public string EvidenceRef { get; set; } = string.Empty;
        /// <summary>Component/agent that made the decision.</summary>
        public string Decider { get; set; } = string.Empty;
        /// <summary>The only action this decision authorises next.</summary>
        public string NextAuthorisedAction { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        /// <summary>Payment identity (paymentId / KoreId / UETR) this decision is scoped to.</summary>
        public string PaymentIdentity { get; set; } = string.Empty;
        /// <summary>Machine-readable outcome code (e.g. AUTHORITY_ABSENT, ACCEPTED_FOR_PURPOSE).</summary>
        public string Code { get; set; } = string.Empty;
        /// <summary>Always true: a FailClosed decision never blocks safe (read-only) reconciliation.</summary>
        public bool ReconciliationPermitted { get; set; } = true;
        public DateTime DecidedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// A truthful partial outcome: which of the four facts exist, and what is still outstanding.
    /// Never claims more than the recorded facts support.
    /// </summary>
    public sealed class PartialSettlementOutcome
    {
        public string PaymentIdentity { get; set; } = string.Empty;
        public List<SettlementFact> Facts { get; set; } = new();
        public bool TransportAcknowledged => Facts.Any(f => f.Kind == SettlementFactKind.TransportAck);
        public bool RailSettled => Facts.Any(f => f.Kind == SettlementFactKind.RailSettlement);
        public bool DestinationPosted => Facts.Any(f => f.Kind == SettlementFactKind.DestinationPosting);
        public bool BeneficiaryCredited => Facts.Any(f => f.Kind == SettlementFactKind.BeneficiaryCredit);
        public bool InternalVaultDelivered => Facts.Any(f => f.Kind == SettlementFactKind.InternalVaultDelivery);
        /// <summary>
        /// Complete ONLY when beneficiary credit is recorded, or internal vault delivery
        /// occurred AND the instruction explicitly named that vault.
        /// </summary>
        public bool IsComplete => BeneficiaryCredited || (InternalVaultDelivered && InternalVaultNamedInInstruction);
        /// <summary>Set by the caller: the delivered vault was explicitly named in the instruction/amendment.</summary>
        public bool InternalVaultNamedInInstruction { get; set; }
        /// <summary>First stage with no recorded fact — the truthful "still outstanding" marker.</summary>
        public string OutstandingStage
        {
            get
            {
                if (!TransportAcknowledged) return nameof(SettlementFactKind.TransportAck);
                if (!RailSettled) return nameof(SettlementFactKind.RailSettlement);
                if (!DestinationPosted) return nameof(SettlementFactKind.DestinationPosting);
                if (!IsComplete) return nameof(SettlementFactKind.BeneficiaryCredit);
                return "NONE";
            }
        }
        public PaymentTruthDecisionRecord? CompletionDecision { get; set; }
    }

    public static class PaymentTruthControls
    {
        /// <summary>Rule id stamped on decisions produced by these controls.</summary>
        public const string RuleId = "SETTLEMENT-TRUTH-CORE";
        /// <summary>Rule version stamped on decisions produced by these controls.</summary>
        public const string RuleVersion = "1.0.0";

        /// <summary>Produce a fail-closed decision record. Used whenever evidence is absent or ambiguous.</summary>
        public static PaymentTruthDecisionRecord FailClosed(
            string scope, string evidenceRef, string decider, string reason, string nextAuthorisedAction = "CONTINUE_RECONCILIATION")
            => new()
            {
                Decision = PaymentTruthDecision.FailClosed,
                Scope = scope,
                RuleId = RuleId,
                RuleVersion = RuleVersion,
                EvidenceRef = evidenceRef ?? string.Empty,
                Decider = decider,
                NextAuthorisedAction = nextAuthorisedAction,
                Reason = reason
            };

        /// <summary>Produce an accept-for-purpose decision record. Caller must supply real evidence.</summary>
        public static PaymentTruthDecisionRecord AcceptForPurpose(
            string scope, string evidenceRef, string decider, string reason, string nextAuthorisedAction)
            => new()
            {
                Decision = PaymentTruthDecision.AcceptForPurpose,
                Scope = scope,
                RuleId = RuleId,
                RuleVersion = RuleVersion,
                EvidenceRef = evidenceRef ?? string.Empty,
                Decider = decider,
                NextAuthorisedAction = nextAuthorisedAction,
                Reason = reason
            };

        /// <summary>
        /// A decision record only authorises a completion claim when every contract field
        /// is present, the decision is explicit AcceptForPurpose, and the scope matches.
        /// Absent or ambiguous records never authorise a claim.
        /// </summary>
        public static bool IsAuthoritativeFor(PaymentTruthDecisionRecord? record, string scope)
            => record != null
               && record.Decision == PaymentTruthDecision.AcceptForPurpose
               && !string.IsNullOrWhiteSpace(record.Scope)
               && string.Equals(record.Scope, scope, StringComparison.OrdinalIgnoreCase)
               && !string.IsNullOrWhiteSpace(record.RuleId)
               && !string.IsNullOrWhiteSpace(record.RuleVersion)
               && !string.IsNullOrWhiteSpace(record.EvidenceRef)
               && !string.IsNullOrWhiteSpace(record.Decider)
               && !string.IsNullOrWhiteSpace(record.NextAuthorisedAction);

        /// <summary>
        /// Evaluate a completion claim. Returns an authoritative record when the supplied
        /// record is valid for the scope; otherwise returns a FailClosed record so the
        /// caller has an auditable artefact for why the claim was refused.
        /// </summary>
        public static PaymentTruthDecisionRecord EvaluateCompletionClaim(
            string scope,
            string paymentIdentity,
            string evidenceRef,
            string decider,
            PaymentTruthDecisionRecord? suppliedDecision = null)
        {
            if (IsAuthoritativeFor(suppliedDecision, scope))
            {
                return suppliedDecision!;
            }

            return FailClosed(
                scope,
                evidenceRef,
                decider,
                suppliedDecision == null
                    ? $"No decision record supplied for '{scope}' on {paymentIdentity}; completion claim refused."
                    : $"Decision record for {paymentIdentity} is ambiguous or out of scope for '{scope}'; completion claim refused.");
        }

        /// <summary>
        /// Vault promotion rule: internal/vault delivery may only satisfy a beneficiary
        /// credit claim when the instruction (or amendment) explicitly named that vault.
        /// </summary>
        public static PaymentTruthDecisionRecord EvaluateVaultCreditPromotion(
            string paymentIdentity,
            string deliveredVaultId,
            string? instructionNamedVaultId,
            string evidenceRef,
            string decider)
        {
            if (!string.IsNullOrWhiteSpace(deliveredVaultId)
                && !string.IsNullOrWhiteSpace(instructionNamedVaultId)
                && string.Equals(deliveredVaultId, instructionNamedVaultId, StringComparison.OrdinalIgnoreCase))
            {
                return AcceptForPurpose(
                    nameof(SettlementFactKind.InternalVaultDelivery),
                    evidenceRef,
                    decider,
                    $"Vault {deliveredVaultId} was explicitly named in the instruction for {paymentIdentity}; delivery counts as the instructed destination.",
                    "RECONCILE_FORMAL_POSTING");
            }

            return FailClosed(
                nameof(SettlementFactKind.InternalVaultDelivery),
                evidenceRef,
                decider,
                $"Delivery to vault '{deliveredVaultId}' for {paymentIdentity} was not explicitly instructed; it must not be promoted to beneficiary credit.");
        }

        /// <summary>
        /// Canonical beneficiary-identity fingerprint. Computed at instruction
        /// authentication time and re-verified at every hop/adapter/retry/alternate route.
        /// </summary>
        public static string HashBeneficiaryIdentity(
            string? beneficiaryName,
            string? beneficiaryAccount,
            string? beneficiaryBankOrBic,
            string? currency)
        {
            var canonical = string.Join("|",
                (beneficiaryName ?? string.Empty).Trim().ToUpperInvariant(),
                (beneficiaryAccount ?? string.Empty).Trim().ToUpperInvariant(),
                (beneficiaryBankOrBic ?? string.Empty).Trim().ToUpperInvariant(),
                (currency ?? string.Empty).Trim().ToUpperInvariant());
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(canonical));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        /// <summary>
        /// Reject beneficiary-account mutation after instruction authentication. Returns
        /// FailClosed whenever the current identity does not match the authenticated hash.
        /// </summary>
        public static PaymentTruthDecisionRecord VerifyBeneficiaryIdentity(
            string paymentIdentity,
            string authenticatedIdentityHash,
            string currentIdentityHash,
            string decider)
        {
            if (!string.IsNullOrWhiteSpace(authenticatedIdentityHash)
                && string.Equals(authenticatedIdentityHash, currentIdentityHash, StringComparison.OrdinalIgnoreCase))
            {
                return AcceptForPurpose(
                    "BeneficiaryIdentity",
                    authenticatedIdentityHash,
                    decider,
                    $"Beneficiary identity for {paymentIdentity} matches the authenticated instruction.",
                    "CONTINUE_EXECUTION");
            }

            return FailClosed(
                "BeneficiaryIdentity",
                currentIdentityHash ?? string.Empty,
                decider,
                $"Beneficiary identity for {paymentIdentity} changed after instruction authentication; mutation rejected.");
        }

        /// <summary>Create a fact record. Facts are the only currency of truth.</summary>
        public static SettlementFact NewFact(
            SettlementFactKind kind, string paymentIdentity, string evidenceRef, string source, string detail = "")
            => new()
            {
                Kind = kind,
                PaymentIdentity = paymentIdentity,
                EvidenceRef = evidenceRef ?? string.Empty,
                Source = source,
                Detail = detail
            };

        /// <summary>Build the partial outcome from recorded facts. Never overclaims.</summary>
        public static PartialSettlementOutcome BuildOutcome(
            string paymentIdentity,
            IEnumerable<SettlementFact> facts,
            bool internalVaultNamedInInstruction = false,
            PaymentTruthDecisionRecord? completionDecision = null)
            => new()
            {
                PaymentIdentity = paymentIdentity,
                Facts = facts.ToList(),
                InternalVaultNamedInInstruction = internalVaultNamedInInstruction,
                CompletionDecision = completionDecision
            };
    }

    /// <summary>
    /// Execution guard enforcing "no second execution for the same payment identity".
    /// In-memory; process-wide. For distributed deployments a durable implementation of
    /// <see cref="ISettlementExecutionGuard"/> must be substituted — the contract is the
    /// same: TryBegin returns false when the identity already ran or is in flight.
    /// </summary>
    public interface ISettlementExecutionGuard
    {
        /// <summary>
        /// Attempt to begin execution for a payment identity. Returns true only for the
        /// first caller; a retry/callback/failover for an in-flight or completed
        /// identity returns false and MUST NOT re-execute.
        /// </summary>
        bool TryBegin(string paymentIdentity, out SettlementExecutionRecord record);
        void MarkCompleted(string paymentIdentity);
        void MarkFailed(string paymentIdentity, string reason);
        SettlementExecutionRecord? Get(string paymentIdentity);
    }

    public sealed class SettlementExecutionRecord
    {
        public string PaymentIdentity { get; set; } = string.Empty;
        public string Status { get; set; } = "InFlight"; // InFlight | Completed | Failed
        public DateTime FirstAttemptAt { get; set; } = DateTime.UtcNow;
        public DateTime LastTransitionAt { get; set; } = DateTime.UtcNow;
        public string FailureReason { get; set; } = string.Empty;
        public int AttemptCount { get; set; } = 1;
    }

    /// <summary>
    /// In-memory execution-guard core. Safe default for retries/callbacks inside
    /// one process. Use <see cref="InMemorySettlementExecutionGuard"/> (or
    /// <see cref="PaymentTruthStores.ResolveExecutionGuard"/>) for the
    /// production-resolved implementation.
    /// </summary>
    public sealed class MemorySettlementExecutionGuard : ISettlementExecutionGuard
    {
        private readonly ConcurrentDictionary<string, SettlementExecutionRecord> _executions = new();

        public bool TryBegin(string paymentIdentity, out SettlementExecutionRecord record)
        {
            var fresh = new SettlementExecutionRecord { PaymentIdentity = paymentIdentity };
            var existing = _executions.GetOrAdd(paymentIdentity, fresh);
            if (!ReferenceEquals(existing, fresh))
            {
                lock (existing)
                {
                    existing.AttemptCount++;
                    existing.LastTransitionAt = DateTime.UtcNow;
                }
                record = existing;
                return false;
            }
            record = fresh;
            return true;
        }

        public void MarkCompleted(string paymentIdentity)
        {
            if (_executions.TryGetValue(paymentIdentity, out var record))
            {
                lock (record)
                {
                    record.Status = "Completed";
                    record.LastTransitionAt = DateTime.UtcNow;
                }
            }
        }

        public void MarkFailed(string paymentIdentity, string reason)
        {
            if (_executions.TryGetValue(paymentIdentity, out var record))
            {
                lock (record)
                {
                    record.Status = "Failed";
                    record.FailureReason = reason ?? string.Empty;
                    record.LastTransitionAt = DateTime.UtcNow;
                }
            }
        }

        public SettlementExecutionRecord? Get(string paymentIdentity)
            => _executions.TryGetValue(paymentIdentity, out var record) ? record : null;

        /// <summary>
        /// Restore a previously persisted record (latest snapshot wins). Used only
        /// by the durable JSONL decorator when replaying its append-only log.
        /// </summary>
        internal void Restore(SettlementExecutionRecord record)
        {
            _executions[record.PaymentIdentity] = record;
        }
    }

    /// <summary>
    /// Settlement execution guard facade. Resolves its backing through
    /// <see cref="PaymentTruthStores.ResolveExecutionGuard"/>: a durable JSONL
    /// store when a store directory is configured, the in-memory core otherwise
    /// (non-production only — Production without a durable path fails closed).
    /// The name is retained for source compatibility with existing consumers.
    /// </summary>
    public sealed class InMemorySettlementExecutionGuard : ISettlementExecutionGuard
    {
        private readonly ISettlementExecutionGuard _inner;

        public InMemorySettlementExecutionGuard()
            : this(PaymentTruthStores.ResolveExecutionGuard())
        {
        }

        internal InMemorySettlementExecutionGuard(ISettlementExecutionGuard inner)
        {
            _inner = inner;
        }

        public bool TryBegin(string paymentIdentity, out SettlementExecutionRecord record)
            => _inner.TryBegin(paymentIdentity, out record);

        public void MarkCompleted(string paymentIdentity)
            => _inner.MarkCompleted(paymentIdentity);

        public void MarkFailed(string paymentIdentity, string reason)
            => _inner.MarkFailed(paymentIdentity, reason);

        public SettlementExecutionRecord? Get(string paymentIdentity)
            => _inner.Get(paymentIdentity);
    }
}
