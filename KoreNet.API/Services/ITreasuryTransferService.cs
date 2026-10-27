using Fabric.Data.Data.Models;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ITreasuryTransferService
    {
        Task<TreasuryTransfer> CreateTransferAsync(TreasuryTransfer transfer);
        Task<TreasuryTransfer> CreateBankTransferAsync(TreasuryTransfer transfer, string idempotencyKey);
        Task<TreasuryTransfer?> GetTransferAsync(string transferId);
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
    }
}
