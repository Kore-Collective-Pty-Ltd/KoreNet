using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// Reconciliation state of a scoped decision history. Consumes
    /// <see cref="PaymentTruthDecisionRecord.ReconciliationPermitted"/> — the flag the
    /// contract writes on every record but previously had no production consumer.
    /// </summary>
    public enum ReleaseReconciliationState
    {
        /// <summary>No decision records exist for the payment+scope.</summary>
        NoDecision = 0,
        /// <summary>Decision(s) exist with no FailClosed record — clean authority.</summary>
        Clean = 1,
        /// <summary>
        /// An accepted decision exists and every subsequent closure is an
        /// AUTHORITY_CONFLICTING append that permits reconciliation — the false-brick
        /// pattern (gate passed once, then refused on retry under the old volatile
        /// evidence ref). Candidate for manual release review — never auto-released.
        /// </summary>
        ReconcilableConflict = 2,
        /// <summary>
        /// A closure exists that is not an authority-conflict replay, or no accepted
        /// base decision exists — a genuine authority conflict. Stays closed.
        /// </summary>
        GenuineConflict = 3
    }

    /// <summary>Verdict of reconciling one payment's decision history for a scope.</summary>
    public sealed record ReleaseReconciliationVerdict(
        ReleaseReconciliationState State,
        int AcceptedCount,
        int ConflictedCount,
        string? LatestAcceptedDecisionId,
        string Detail);

    /// <summary>
    /// Classifies a payment's decision records for a scope. Fail-closed:
    /// anything that is not the exact false-brick pattern is a genuine conflict.
    /// </summary>
    public static class ReleaseDecisionReconciliation
    {
        public const string AuthorityConflictingCode = "AUTHORITY_CONFLICTING";

        public static ReleaseReconciliationVerdict Classify(
            IReadOnlyList<PaymentTruthDecisionRecord> records, string scope)
        {
            var scoped = records
                .Where(r => r.Scope == scope)
                .OrderBy(r => r.DecidedAt)
                .ThenBy(r => r.DecisionRecordId)
                .ToArray();
            if (scoped.Length == 0)
            {
                return new ReleaseReconciliationVerdict(
                    ReleaseReconciliationState.NoDecision, 0, 0, null,
                    $"No decisions recorded for scope '{scope}'.");
            }

            var accepted = scoped.Where(r => r.Decision == PaymentTruthDecision.AcceptForPurpose).ToArray();
            var closed = scoped.Where(r => r.Decision == PaymentTruthDecision.FailClosed).ToArray();
            var latestAccepted = accepted.LastOrDefault()?.DecisionRecordId;

            if (closed.Length == 0)
            {
                return new ReleaseReconciliationVerdict(
                    ReleaseReconciliationState.Clean, accepted.Length, 0, latestAccepted,
                    $"{accepted.Length} accepted decision(s), no closures.");
            }

            var first = scoped[0];
            var allConflictsPermit = closed.All(r =>
                r.Code == AuthorityConflictingCode && r.ReconciliationPermitted);
            if (first.Decision == PaymentTruthDecision.AcceptForPurpose
                && accepted.Length > 0
                && allConflictsPermit)
            {
                return new ReleaseReconciliationVerdict(
                    ReleaseReconciliationState.ReconcilableConflict,
                    accepted.Length, closed.Length, latestAccepted,
                    $"Accepted decision '{latestAccepted}' followed by {closed.Length} " +
                    "authority-conflict closure(s) that permit reconciliation — " +
                    "release-review candidate, not auto-release.");
            }

            var foreign = closed.Where(r =>
                r.Code != AuthorityConflictingCode || !r.ReconciliationPermitted).ToArray();
            return new ReleaseReconciliationVerdict(
                ReleaseReconciliationState.GenuineConflict,
                accepted.Length, closed.Length, latestAccepted,
                accepted.Length == 0
                    ? $"No accepted decision for scope '{scope}'; {closed.Length} closure(s) stand."
                    : $"{foreign.Length} non-conflict or non-permitted closure(s) — authority conflict stands.");
        }

        public static async Task<ReleaseReconciliationVerdict> ResolveAsync(
            IInternalOutcomeDecisionLedger ledger, string paymentId, string scope,
            CancellationToken cancellationToken = default)
        {
            var records = await ledger.GetDecisionsAsync(paymentId, cancellationToken);
            return Classify(records, scope);
        }
    }
}
