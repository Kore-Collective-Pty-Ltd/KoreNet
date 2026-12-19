using Fabric.Data.Data.Models;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
namespace KoreNet.API.Services
{
    /// <summary>Result of a DLQ truth-guard conflict sweep — counts, never releases.</summary>
    public sealed class TruthGuardConflictSweep
    {
        public int Scanned { get; set; }
        public int ReviewCandidates { get; set; }
        public int GenuineConflicts { get; set; }
        public int Clean { get; set; }
        public int NoDecision { get; set; }
        public List<string> ReviewCandidateIds { get; } = new();
    }

    public interface ITreasuryTransferService
    {
        Task<TreasuryTransfer> CreateTransferAsync(TreasuryTransfer transfer);
        Task<TreasuryTransfer> CreateBankTransferAsync(TreasuryTransfer transfer, string idempotencyKey);
        Task<TreasuryTransfer?> GetTransferAsync(string transferId);
        /// <summary>Resolves a transfer by UETR for RTN evidence correlation.</summary>
        Task<TreasuryTransfer?> GetTransferByUetrAsync(string uetr, CancellationToken ct = default);
        /// <summary>
        /// Idempotently registers a bank-rail (node-desk crossing) transfer so
        /// RTN evidence can correlate. Keyed on TransferId; a replay returns the
        /// existing row. The row is parked at MovementStatus=DISPATCHED — outside
        /// the pending-claim and reconciliation sweeps — until terminal evidence
        /// or the reconciler resolves it.
        /// </summary>
        Task<TreasuryTransfer> RegisterRtnTransferAsync(TreasuryTransfer transfer, CancellationToken ct = default);
        Task<TreasuryTransfer> UpdateTransferStatusAsync(string transferId, string status, string? providerReference = null, string? errorMessage = null);
        /// <summary>
        /// Atomically claims pending transfers by setting a processing lease.
        /// Returns only transfers whose lease has expired or is null,
        /// and whose ProviderReference is null or starts with "DEVIN-".
        /// </summary>
        Task<IReadOnlyList<TreasuryTransfer>> ClaimPendingTransfersAsync(int batchSize, TimeSpan leaseTimeout, CancellationToken ct = default);
        /// <summary>Marks a transfer as successfully dispatched to the SWIFT/ACH rail.</summary>
        Task<TreasuryTransfer> MarkDispatchedAsync(string transferId, string uetr, CancellationToken ct = default);
        Task<TreasuryTransfer> RecordBankDispatchAsync(string transferId, string uetr,
            string? providerReference, string provider, string rail, CancellationToken ct = default);
        Task<TreasuryTransfer> MarkDispatchUnknownAsync(string transferId, CancellationToken ct = default);
        Task<bool> TryBeginBankDispatchAsync(string transferId, CancellationToken ct = default);
        /// <summary>Holds a matched transfer outside the dispatch queue until its runbook is approved.</summary>
        Task<TreasuryTransfer> MarkPendingApprovalAsync(string transferId, string approvalReference, CancellationToken ct = default);
        /// <summary>
        /// Records a failed dispatch attempt: increments AttemptCount, extends lease for backoff,
        /// stores error detail. If maxAttempts is reached, sets MovementStatus=DLQ and Status=FAILED.
        /// </summary>
        Task<TreasuryTransfer> RecordDispatchFailureAsync(string transferId, string errorDetail, int maxAttempts, TimeSpan leaseTimeout, CancellationToken ct = default);
        /// <summary>Returns count of PENDING transfers (backlog health metric).</summary>
        Task<int> GetPendingBacklogCountAsync(CancellationToken ct = default);
        /// <summary>Returns the oldest pending transfer CreatedAt, or null if no pending transfers.</summary>
        Task<DateTime?> GetOldestPendingTransferCreatedAtAsync(CancellationToken ct = default);
        // ── Reconciliation ────────────────────────────────────────────────────────
        /// <summary>
        /// Returns DISPATCHED transfers whose CompletedAt is older than <paramref name="olderThan"/>,
        /// up to <paramref name="batchSize"/>. Used by the reconciliation worker.
        /// </summary>
        Task<IReadOnlyList<TreasuryTransfer>> GetDispatchedForReconciliationAsync(
            int batchSize, TimeSpan olderThan, CancellationToken ct = default);
        /// <summary>
        /// Marks a DISPATCHED transfer as finally settled (COMPLETED).
        /// </summary>
        Task<TreasuryTransfer> MarkSettledAsync(string transferId, string? providerStatus, CancellationToken ct = default);
        /// <summary>
        /// Marks a DISPATCHED transfer as finally failed (FAILED). Called on settlement timeout or
        /// confirmed provider failure during reconciliation.
        /// </summary>
        Task<TreasuryTransfer> MarkSettlementFailedAsync(string transferId, string reason, CancellationToken ct = default);
        /// <summary>
        /// Sweeps DLQ'd transfers against the settlement-truth decision ledger,
        /// consuming ReconciliationPermitted: transfers whose release history is an
        /// accepted decision followed by authority-conflict closures (the volatile
        /// EvidenceRef false-brick) are flagged RELEASE_REVIEW_REQUIRED and audited —
        /// never auto-requeued or released.
        /// </summary>
        Task<TruthGuardConflictSweep> SweepTruthGuardConflictsAsync(
            Microsoft.Extensions.Configuration.IConfiguration configuration,
            int batchSize = 200, CancellationToken ct = default);
        // ── Two-ACK settlement evidence contract ─────────────────────────────────
        /// <summary>
        /// ACK_POSTING_ACCEPTED — early authority evidence: the bank agent node
        /// (RTN) accepted the posting instruction. Anchored independently in
        /// fabric.kore_id_anchors; non-terminal — permits escrow release, does
        /// NOT assert beneficiary credit.
        /// </summary>
        Task RecordPostingAcceptanceAsync(string transferId, string? koreId, string? uetr,
            string? nodeId, string? acceptanceReference, string? upstreamDigest,
            string? bankId = null, CancellationToken ct = default);
        /// <summary>
        /// ACK_BENEFICIARY_CREDITED — final bank evidence (MT910 / camt.054 /
        /// core-ledger response): beneficiary credit proven. Anchored
        /// independently; distinct from posting acceptance.
        /// </summary>
        Task RecordBeneficiaryCreditAsync(string transferId, string? koreId, string? uetr,
            string? bankReference, string? upstreamDigest, CancellationToken ct = default);
    }
}
