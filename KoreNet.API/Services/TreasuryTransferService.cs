using KoreNet.API.Utilities;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using global::Common.Fabric.Audit;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public class TreasuryTransferService : ITreasuryTransferService
    {
        private readonly FabricDbContext _context;
        private readonly IAuditTrail _auditTrail;

        public TreasuryTransferService(FabricDbContext context, IAuditTrail auditTrail)
        {
            _context = context;
            _auditTrail = auditTrail;
        }

        public async Task<TreasuryTransfer> CreateTransferAsync(TreasuryTransfer transfer)
        {
            transfer.TransferId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 32);
            transfer.CreatedAt = DateTime.UtcNow;
            transfer.Status = TransferStatus.Pending;
            transfer.MovementStatus = "PENDING";

            _context.TreasuryTransfers.Add(transfer);
            await _context.SaveChangesAsync();

            await _auditTrail.LogAsync("TransferCreated", new
            {
                transferId = transfer.TransferId,
                fromVaultId = LogSanitizer.MaskVaultId(transfer.FromVaultId),
                toRecipientCode = transfer.ToRecipientCode,
                amount = transfer.Amount,
                currency = transfer.Currency,
                transferType = transfer.TransferType
            });

            return transfer;
        }

        public async Task<TreasuryTransfer?> GetTransferAsync(string transferId)
        {
            return await _context.TreasuryTransfers.FindAsync(transferId);
        }

        public async Task<TreasuryTransfer> UpdateTransferStatusAsync(string transferId, string status, string? providerReference = null, string? errorMessage = null)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync(transferId);
            if (transfer == null)
                throw new InvalidOperationException($"Transfer {transferId} not found");

            transfer.Status = status;
            transfer.ProviderReference = providerReference;
            transfer.ErrorMessage = errorMessage;

            if (status is TransferStatus.Dispatched or TransferStatus.Completed)
                transfer.CompletedAt = DateTime.UtcNow;
            else if (status is TransferStatus.Failed)
                transfer.FailedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync();

            await _auditTrail.LogAsync("TransferStatusUpdated", new
            {
                transferId,
                status,
                providerReference = LogSanitizer.SanitizeForLog(providerReference ?? ""),
                errorMessage = LogSanitizer.SanitizeForLog(errorMessage ?? "")
            });

            return transfer;
        }

        public async Task<IReadOnlyList<TreasuryTransfer>> ClaimPendingTransfersAsync(int batchSize, TimeSpan leaseTimeout, CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;

            // Pick up transfers that are:
            //  (a) PENDING movement status OR stuck with a DEVIN- synthetic reference
            //  (b) NOT currently leased (lease is null or expired)
            //  (c) NOT already in terminal state (DISPATCHED or DLQ)
            var candidates = await _context.TreasuryTransfers
                .Where(t =>
                    (t.MovementStatus == "PENDING" ||
                     t.MovementStatus == "PROCESSING" ||
                     (t.ProviderReference != null && t.ProviderReference.StartsWith("DEVIN-"))) &&
                    t.MovementStatus != "DLQ" &&
                    t.MovementStatus != "DISPATCHED" &&
                    (t.ProcessingLeaseUntil == null || t.ProcessingLeaseUntil < now))
                .OrderBy(t => t.CreatedAt)
                .Take(batchSize)
                .ToListAsync(ct);

            if (candidates.Count == 0)
                return [];

            var leaseUntil = now + leaseTimeout;
            foreach (var t in candidates)
            {
                t.MovementStatus = "PROCESSING";
                t.ProcessingLeaseUntil = leaseUntil;
            }

            await _context.SaveChangesAsync(ct);
            return candidates;
        }

        public async Task<TreasuryTransfer> MarkDispatchedAsync(string transferId, string uetr, CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");

            transfer.Uetr = uetr;
            transfer.ProviderReference = uetr;
            transfer.MovementStatus = "DISPATCHED";
            transfer.Status = TransferStatus.Dispatched;
            transfer.CompletedAt = DateTime.UtcNow;
            transfer.ProcessingLeaseUntil = null;
            transfer.ErrorMessage = null;

            await _context.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TransferDispatched", new
            {
                transferId,
                uetr = LogSanitizer.SanitizeForLog(uetr),
                provider = "WellsFargo",
                rail = "SWIFT"
            });

            return transfer;
        }

        public async Task<TreasuryTransfer> MarkPendingApprovalAsync(
            string transferId,
            string approvalReference,
            CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");

            transfer.MovementStatus = "PENDING_APPROVAL";
            transfer.Status = TransferStatus.Pending;
            transfer.ProviderReference = approvalReference;
            transfer.ProcessingLeaseUntil = null;
            transfer.ErrorMessage = null;
            transfer.LastError = null;

            await _context.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TransferApprovalRequired", new
            {
                transferId,
                approvalReference = LogSanitizer.SanitizeForLog(approvalReference),
                provider = "Bitcoin",
                rail = "BTC_ONCHAIN"
            });

            return transfer;
        }

        public async Task<TreasuryTransfer> RecordDispatchFailureAsync(string transferId, string errorDetail, int maxAttempts, TimeSpan leaseTimeout, CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");

            transfer.AttemptCount++;
            transfer.LastError = errorDetail;
            transfer.ErrorMessage = errorDetail.Length > 1000 ? errorDetail[..1000] : errorDetail;

            if (transfer.AttemptCount >= maxAttempts)
            {
                transfer.MovementStatus = "DLQ";
                transfer.Status = TransferStatus.Failed;
                transfer.FailedAt = DateTime.UtcNow;
                transfer.ProcessingLeaseUntil = null;
            }
            else
            {
                // Exponential backoff: lease extension = leaseTimeout * 2^(attempt-1)
                var backoffFactor = (int)Math.Pow(2, transfer.AttemptCount - 1);
                transfer.ProcessingLeaseUntil = DateTime.UtcNow + leaseTimeout * backoffFactor;
                transfer.MovementStatus = "PENDING";
            }

            await _context.SaveChangesAsync(ct);
            return transfer;
        }

        public async Task<int> GetPendingBacklogCountAsync(CancellationToken ct = default)
        {
            return await _context.TreasuryTransfers
                .Where(t => t.MovementStatus == "PENDING" || t.MovementStatus == "PROCESSING")
                .CountAsync(ct);
        }

        public async Task<DateTime?> GetOldestPendingTransferCreatedAtAsync(CancellationToken ct = default)
        {
            return await _context.TreasuryTransfers
                .Where(t => t.MovementStatus == "PENDING")
                .OrderBy(t => t.CreatedAt)
                .Select(t => (DateTime?)t.CreatedAt)
                .FirstOrDefaultAsync(ct);
        }

        // ── Reconciliation ────────────────────────────────────────────────────────

        public async Task<IReadOnlyList<TreasuryTransfer>> GetDispatchedForReconciliationAsync(
            int batchSize, TimeSpan olderThan, CancellationToken ct = default)
        {
            var cutoff = DateTime.UtcNow - olderThan;
            return await _context.TreasuryTransfers
                .Where(t => t.MovementStatus == "DISPATCHED"
                         && t.CompletedAt != null
                         && t.CompletedAt < cutoff)
                .OrderBy(t => t.CompletedAt)
                .Take(batchSize)
                .ToListAsync(ct);
        }

        public async Task<TreasuryTransfer> MarkSettledAsync(
            string transferId, string? providerStatus, CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");

            transfer.MovementStatus = "SETTLED";
            transfer.Status = TransferStatus.Completed;
            transfer.CompletedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TransferSettled", new
            {
                transferId,
                providerStatus = LogSanitizer.SanitizeForLog(providerStatus ?? ""),
            });

            return transfer;
        }

        public async Task<TreasuryTransfer> MarkSettlementFailedAsync(
            string transferId, string reason, CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");

            transfer.MovementStatus = "DLQ";
            transfer.Status = TransferStatus.Failed;
            transfer.FailedAt = DateTime.UtcNow;
            transfer.LastError = reason;
            transfer.ErrorMessage = reason.Length > 1000 ? reason[..1000] : reason;

            await _context.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TransferSettlementFailed", new
            {
                transferId,
                reason = LogSanitizer.SanitizeForLog(reason)
            });

            return transfer;
        }
    }
}

