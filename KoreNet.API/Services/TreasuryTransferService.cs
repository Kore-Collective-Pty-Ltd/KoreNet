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
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.SqlClient;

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

        public async Task<TreasuryTransfer> CreateBankTransferAsync(TreasuryTransfer transfer, string idempotencyKey)
        {
            if (string.IsNullOrWhiteSpace(idempotencyKey) || idempotencyKey.Length > 128
                || string.IsNullOrWhiteSpace(transfer.InitiatedBy))
                throw new ArgumentException("A caller-bound idempotency key is required");
            var identity = JsonSerializer.Serialize(new[] { transfer.InitiatedBy, idempotencyKey });
            transfer.TransferId = "BANK-" + Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(identity)))[..45];
            var existing = await _context.TreasuryTransfers.AsNoTracking().SingleOrDefaultAsync(row => row.TransferId == transfer.TransferId);
            if (existing == null)
            {
                transfer.CreatedAt = DateTime.UtcNow;
                transfer.Status = TransferStatus.Pending;
                transfer.MovementStatus = "PENDING";
                _context.TreasuryTransfers.Add(transfer);
                try { await _context.SaveChangesAsync(); }
                catch (DbUpdateException error) when (error.InnerException is SqlException { Number: 2601 or 2627 })
                {
                    _context.Entry(transfer).State = EntityState.Detached;
                    existing = await _context.TreasuryTransfers.AsNoTracking().SingleOrDefaultAsync(row => row.TransferId == transfer.TransferId);
                    if (existing == null) throw;
                }
            }
            if (existing != null && (existing.FromVaultId != transfer.FromVaultId
                || existing.ToRecipientCode != transfer.ToRecipientCode || existing.ReservationId != transfer.ReservationId
                || existing.Amount != transfer.Amount || existing.Currency != transfer.Currency
                || existing.TransferType != transfer.TransferType || existing.Provider != transfer.Provider
                || existing.Method != transfer.Method || existing.DestinationDetails != transfer.DestinationDetails
                || existing.Metadata != transfer.Metadata || existing.WebhookUrl != transfer.WebhookUrl))
                throw new InvalidOperationException("IDEMPOTENCY_CONFLICT");
            var result = existing ?? transfer;
            await _auditTrail.LogAsync("BankTransferQueued", new { transferId = result.TransferId,
                correlationId = result.TransferId, replay = existing != null, movementStatus = result.MovementStatus });
            return result;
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

            var candidates = await _context.TreasuryTransfers
                .Where(t =>
                    (t.MovementStatus == "PENDING" ||
                     t.MovementStatus == "PROCESSING") &&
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

            try
            {
                await _context.SaveChangesAsync(ct);
                return candidates;
            }
            catch (DbUpdateConcurrencyException)
            {
                foreach (var candidate in candidates)
                    _context.Entry(candidate).State = EntityState.Detached;
                await _auditTrail.LogAsync("TransferClaimConflict", new { claimed = false, dispatchAttempted = false });
                return [];
            }
        }

        public async Task<TreasuryTransfer> MarkDispatchedAsync(string transferId, string uetr, CancellationToken ct = default)
            => await RecordBankDispatchAsync(transferId, uetr, uetr, "UNKNOWN", "UNKNOWN", ct);

        public async Task<TreasuryTransfer> RecordBankDispatchAsync(string transferId, string uetr,
            string? providerReference, string provider, string rail, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(uetr))
                throw new ArgumentException("Bank acknowledgement UETR is required", nameof(uetr));
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");

            var reference = string.IsNullOrWhiteSpace(providerReference) ? uetr : providerReference;
            if (transfer.MovementStatus is "DISPATCHED" or "SETTLED")
            {
                if (transfer.Uetr != uetr || transfer.ProviderReference != reference)
                    throw new InvalidOperationException("BANK_ACKNOWLEDGEMENT_CONFLICT");
                return transfer;
            }
            if (transfer.MovementStatus is not "PROCESSING" and not "SUBMITTING")
                throw new InvalidOperationException("Transfer is not awaiting bank dispatch acknowledgement");

            transfer.Uetr = uetr;
            transfer.ProviderReference = reference;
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
                provider,
                rail
            });

            return transfer;
        }

        public async Task<bool> TryBeginBankDispatchAsync(string transferId, CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;
            var changed = await _context.TreasuryTransfers
                .Where(transfer => transfer.TransferId == transferId && transfer.MovementStatus == "PROCESSING"
                    && transfer.ProcessingLeaseUntil != null && transfer.ProcessingLeaseUntil > now)
                .ExecuteUpdateAsync(update => update.SetProperty(transfer => transfer.MovementStatus, "SUBMITTING"), ct);
            return changed == 1;
        }

        public async Task<TreasuryTransfer> MarkDispatchUnknownAsync(string transferId, CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");
            await _context.Entry(transfer).ReloadAsync(ct);
            if (_context.Entry(transfer).State == EntityState.Detached)
                throw new InvalidOperationException("Transfer disappeared during dispatch reconciliation");
            if (transfer.MovementStatus is "DISPATCHED" or "SETTLED" or "DLQ" or "PENDING_APPROVAL" or "UNKNOWN")
                return transfer;
            if (transfer.MovementStatus is not "SUBMITTING")
                throw new InvalidOperationException("Only an attempted submission may be marked unknown");
            transfer.MovementStatus = "UNKNOWN";
            transfer.ProcessingLeaseUntil = null;
            transfer.LastError = "Bank dispatch outcome requires reconciliation; automatic retry is forbidden.";
            transfer.ErrorMessage = transfer.LastError;
            await _context.SaveChangesAsync(ct);
            await _auditTrail.LogAsync("TransferDispatchUnknown", new { transferId, retryAllowed = false });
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

        public async Task RecordPostingAcceptanceAsync(
            string transferId, string? koreId, string? uetr, string? nodeId,
            string? acceptanceReference, string? upstreamDigest,
            string? bankId = null, CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");

            MergeEvidence(transfer, "postingAcceptance", new
            {
                koreId,
                uetr,
                nodeId,
                acceptanceReference,
                upstreamDigest,
                bankId,
                observedAt = DateTime.UtcNow
            });
            if (!string.IsNullOrWhiteSpace(uetr) && string.IsNullOrWhiteSpace(transfer.Uetr))
                transfer.Uetr = uetr;
            if (!string.IsNullOrWhiteSpace(acceptanceReference) && string.IsNullOrWhiteSpace(transfer.ProviderReference))
                transfer.ProviderReference = acceptanceReference;

            await _context.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TransferPostingAcceptance", new
            {
                transferId,
                koreId,
                nodeId,
                bankId,
                acceptanceReference = LogSanitizer.SanitizeForLog(acceptanceReference ?? "")
            });
        }

        public async Task RecordBeneficiaryCreditAsync(
            string transferId, string? koreId, string? uetr,
            string? bankReference, string? upstreamDigest, CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");

            MergeEvidence(transfer, "beneficiaryCredit", new
            {
                koreId,
                uetr,
                bankReference,
                upstreamDigest,
                observedAt = DateTime.UtcNow
            });
            if (!string.IsNullOrWhiteSpace(bankReference))
                transfer.ProviderReference = bankReference;

            await _context.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("TransferBeneficiaryCredit", new
            {
                transferId,
                koreId,
                bankReference = LogSanitizer.SanitizeForLog(bankReference ?? "")
            });
        }

        private static void MergeEvidence(TreasuryTransfer transfer, string key, object evidence)
        {
            var doc = string.IsNullOrWhiteSpace(transfer.Metadata)
                ? new Dictionary<string, object?>()
                : (JsonSerializer.Deserialize<Dictionary<string, object?>>(transfer.Metadata)
                   ?? new Dictionary<string, object?>());
            doc[key] = evidence;
            transfer.Metadata = JsonSerializer.Serialize(doc);
        }
    }
}

