using KoreNet.API.Utilities;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Gates;
using global::Common.Fabric.Audit;
using global::Common.Fabric.SettlementTruth;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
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
            await AutonomyLatch.RequireAutonomyAsync(_context, "treasury_create_bank_transfer");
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
                catch (DbUpdateException error) when (
                    error.InnerException is Microsoft.Data.SqlClient.SqlException { Number: 2601 or 2627 })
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
        public async Task<TruthGuardConflictSweep> SweepTruthGuardConflictsAsync(
            IConfiguration configuration, int batchSize = 200, CancellationToken ct = default)
        {
            ArgumentNullException.ThrowIfNull(configuration);
            if (batchSize is < 1 or > 1000)
                throw new ArgumentOutOfRangeException(nameof(batchSize));
            // Latch-bound per write: the sweep flags DLQ rows and SaveChangesAsync
            // persists them — a write that cannot consult the latch cannot be stopped.
            await AutonomyLatch.RequireAutonomyAsync(_context, "treasury_sweep_truth_guard_conflicts", ct);
            var ledger = PaymentTruthStores.ResolveDecisionLedger(configuration: configuration);
            var transfers = await _context.TreasuryTransfers
                .Where(t => t.MovementStatus == "DLQ")
                .OrderBy(t => t.CreatedAt).ThenBy(t => t.TransferId)
                .Take(batchSize).ToListAsync(ct);
            var reviewIds = new List<string>();
            var conflicts = 0;
            var noDecision = 0;
            var clean = 0;
            foreach (var transfer in transfers)
            {
                var verdict = await ReleaseDecisionReconciliation.ResolveAsync(
                    ledger, transfer.TransferId, "SettlementRelease", ct);
                switch (verdict.State)
                {
                    case ReleaseReconciliationState.ReconcilableConflict:
                        reviewIds.Add(transfer.TransferId);
                        if (transfer.ErrorMessage?.StartsWith("RELEASE_REVIEW_REQUIRED", StringComparison.Ordinal) == true)
                            break;
                        await _auditTrail.LogAsync("TruthGuardReleaseReviewRequired", new
                        {
                            transferId = transfer.TransferId,
                            correlationId = transfer.TransferId,
                            causationId = verdict.LatestAcceptedDecisionId,
                            timestampUtc = DateTime.UtcNow,
                            eventType = "TruthGuardReleaseReviewRequired",
                            verdict.Detail
                        });
                        transfer.ErrorMessage = $"RELEASE_REVIEW_REQUIRED: {verdict.Detail} | {transfer.ErrorMessage}";
                        await _context.SaveChangesAsync(ct);
                        break;
                    case ReleaseReconciliationState.GenuineConflict:
                        conflicts++;
                        break;
                    case ReleaseReconciliationState.NoDecision:
                        noDecision++;
                        break;
                    default:
                        clean++;
                        break;
                }
            }
            var result = new TruthGuardConflictSweep
            {
                Scanned = transfers.Count,
                ReviewCandidates = reviewIds.Count,
                GenuineConflicts = conflicts,
                NoDecision = noDecision,
                Clean = clean,
            };
            result.ReviewCandidateIds.AddRange(reviewIds);
            await _auditTrail.LogAsync("TruthGuardDlqSweep", new
            {
                result.Scanned, result.ReviewCandidates, result.GenuineConflicts,
                result.NoDecision, result.Clean,
                correlationId = Guid.NewGuid().ToString(),
                causationId = nameof(SweepTruthGuardConflictsAsync),
                timestampUtc = DateTime.UtcNow,
                eventType = "TruthGuardDlqSweep"
            });
            return result;
        }

        public async Task<TreasuryTransfer?> GetTransferAsync(string transferId)
        {
            return await _context.TreasuryTransfers.FindAsync(transferId);
        }
        public async Task<TreasuryTransfer?> GetTransferByUetrAsync(string uetr, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(uetr))
                return null;
            var normalized = uetr.Trim().ToLowerInvariant();
            return await _context.TreasuryTransfers
                .Where(t => t.Uetr != null && t.Uetr.ToLower() == normalized)
                .FirstOrDefaultAsync(ct);
        }
        public async Task<TreasuryTransfer> RegisterRtnTransferAsync(TreasuryTransfer transfer, CancellationToken ct = default)
        {
            // Latch-bound per write: this method persists a TreasuryTransfer row,
            // and a write that cannot consult the latch cannot be stopped.
            await AutonomyLatch.RequireAutonomyAsync(_context, "treasury_register_rtn_transfer", ct);
            if (string.IsNullOrWhiteSpace(transfer.TransferId))
                throw new ArgumentException("RTN transfer registration requires a stable TransferId", nameof(transfer));
            var existing = await _context.TreasuryTransfers.FindAsync([transfer.TransferId], ct);
            if (existing != null)
            {
                await _auditTrail.LogAsync("RtnTransferRegistration_Replay", new
                {
                    transferId = existing.TransferId,
                    uetr = LogSanitizer.SanitizeForLog(transfer.Uetr ?? ""),
                });
                return existing;
            }
            transfer.CreatedAt = DateTime.UtcNow;
            transfer.Status = TransferStatus.Pending;
            transfer.MovementStatus = "DISPATCHED";
            _context.TreasuryTransfers.Add(transfer);
            try
            {
                await _context.SaveChangesAsync(ct);
            }
            catch (DbUpdateException)
            {
                _context.Entry(transfer).State = EntityState.Detached;
                existing = await _context.TreasuryTransfers.FindAsync([transfer.TransferId], ct);
                if (existing == null)
                    throw;
                return existing;
            }
            await _auditTrail.LogAsync("RtnTransferRegistered", new
            {
                transferId = transfer.TransferId,
                uetr = LogSanitizer.SanitizeForLog(transfer.Uetr ?? ""),
                amount = transfer.Amount,
                currency = transfer.Currency,
                transferType = transfer.TransferType,
            });
            return transfer;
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

            // Terminal status transitions must advance MovementStatus off
            // DISPATCHED. The MovementReconciliationWorker selects purely on
            // MovementStatus == "DISPATCHED" — a transfer completed or failed
            // through this path (e.g. the RTN credit-evidence chain) otherwise
            // looks in-flight forever and is dead-lettered by the settlement
            // timeout sweeper even though it already reached a terminal state.
            // Movement vocabulary mirrors MarkSettledAsync /
            // MarkSettlementFailedAsync. Never regress a movement state that
            // has already advanced past DISPATCHED.
            if (transfer.MovementStatus == "DISPATCHED" || transfer.MovementStatus == "PROCESSING" || transfer.MovementStatus == "PENDING")
            {
                if (status is TransferStatus.Completed)
                    transfer.MovementStatus = "SETTLED";
                else if (status is TransferStatus.Failed)
                    transfer.MovementStatus = "DLQ";
            }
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
                    t.TransferType != KoreNet.API.Services.CoreLedger.CoreLedgerDeposits.TransferType &&
                    t.TransferType != "CORE_LEDGER_POSTING" &&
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
            await AutonomyLatch.RequireAutonomyAsync(_context, "treasury_record_bank_dispatch", ct);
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
            await AutonomyLatch.RequireAutonomyAsync(_context, "treasury_mark_dispatch_unknown", ct);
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
                // Age basis falls back to the immutable CreatedAt when CompletedAt is null —
                // a DISPATCHED row with no CompletedAt must still be reconciled (and can still
                // reach the settlement timeout in MovementReconciliationWorker, which is keyed
                // off CreatedAt for the same reason).
                // Terminal Status rows are excluded regardless of a stale MovementStatus:
                // a transfer that already COMPLETED or FAILED must never be swept back up
                // and re-failed by the timeout path (belt-and-braces behind the
                // UpdateTransferStatusAsync movement-advance fix).
                .Where(t => t.MovementStatus == "DISPATCHED"
                         && t.Status != TransferStatus.Completed
                         && t.Status != TransferStatus.Failed
                         && (t.CompletedAt ?? t.CreatedAt) < cutoff)
                .OrderBy(t => t.CompletedAt ?? t.CreatedAt)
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
        // ── Truth-guard conflict sweep ────────────────────────────────────────
        /// <summary>
        /// Consumes <see cref="global::Common.Fabric.SettlementTruth.PaymentTruthDecisionRecord.ReconciliationPermitted"/>:
        /// a DLQ'd transfer whose release history is an accepted decision followed by
        /// authority-conflict closures (the volatile-EvidenceRef false-brick) is flagged
        /// RELEASE_REVIEW_REQUIRED and audited. Never requeued, never released — the
        /// conflict stays closed until a human review decides.
        /// </summary>
        public async Task<TruthGuardConflictSweep> SweepTruthGuardConflictsAsync(
            Microsoft.Extensions.Configuration.IConfiguration configuration,
            int batchSize = 200, CancellationToken ct = default)
        {
            var dlq = await _context.TreasuryTransfers
                .Where(t => t.MovementStatus == "DLQ")
                .OrderBy(t => t.FailedAt ?? t.CreatedAt)
                .Take(batchSize)
                .ToListAsync(ct);

            var ledger = global::Common.Fabric.SettlementTruth.PaymentTruthStores
                .ResolveDecisionLedger(configuration: configuration);
            var sweep = new TruthGuardConflictSweep();
            foreach (var transfer in dlq)
            {
                sweep.Scanned++;
                var verdict = await global::Common.Fabric.SettlementTruth.ReleaseDecisionReconciliation
                    .ResolveAsync(ledger, transfer.TransferId,
                        "SettlementRelease", ct); // TransactionGateTruthGuards.ReleaseScope (internal const)
                switch (verdict.State)
                {
                    case global::Common.Fabric.SettlementTruth.ReleaseReconciliationState.ReconcilableConflict:
                        sweep.ReviewCandidates++;
                        sweep.ReviewCandidateIds.Add(transfer.TransferId);
                        if (transfer.ErrorMessage?.StartsWith("RELEASE_REVIEW_REQUIRED", StringComparison.Ordinal) != true)
                        {
                            var marker = $"RELEASE_REVIEW_REQUIRED truth-guard conflict " +
                                         $"({verdict.AcceptedCount} accepted/{verdict.ConflictedCount} conflicting)";
                            transfer.ErrorMessage = string.IsNullOrEmpty(transfer.ErrorMessage)
                                ? marker : $"{marker} — {transfer.ErrorMessage}";
                            if (transfer.ErrorMessage.Length > 1000)
                                transfer.ErrorMessage = transfer.ErrorMessage[..1000];
                        }
                        await _auditTrail.LogAsync("TruthGuardReleaseReviewRequired", new
                        {
                            transferId = transfer.TransferId,
                            acceptedDecisionId = verdict.LatestAcceptedDecisionId,
                            detail = verdict.Detail
                        });
                        break;
                    case global::Common.Fabric.SettlementTruth.ReleaseReconciliationState.GenuineConflict:
                        sweep.GenuineConflicts++;
                        break;
                    case global::Common.Fabric.SettlementTruth.ReleaseReconciliationState.Clean:
                        sweep.Clean++;
                        break;
                    default:
                        sweep.NoDecision++;
                        break;
                }
            }
            await _context.SaveChangesAsync(ct);
            await _auditTrail.LogAsync("TruthGuardDlqSweep", new
            {
                scanned = sweep.Scanned,
                reviewCandidates = sweep.ReviewCandidates,
                genuineConflicts = sweep.GenuineConflicts,
                clean = sweep.Clean,
                noDecision = sweep.NoDecision,
                reviewCandidateIds = sweep.ReviewCandidateIds
            });
            return sweep;
        }

        public async Task RecordPostingAcceptanceAsync(
            string transferId, string? koreId, string? uetr,
            string? nodeId, string? acceptanceReference, string? upstreamDigest,
            string? bankId = null, CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");
            _context.KoreIdAnchors.Add(new Fabric.Data.Entities.KoreIdAnchorEntity
            {
                Id = Guid.NewGuid(),
                KoreId = (koreId ?? transfer.TransferId).Length > 34 ? (koreId ?? transfer.TransferId)[..34] : (koreId ?? transfer.TransferId),
                Uetr = string.IsNullOrWhiteSpace(uetr) ? transfer.Uetr : uetr,
                SettlementReference = transferId,
                AnchorType = "ACK_POSTING_ACCEPTED",
                AnchorStatus = "ACTIVE",
                Amount = transfer.Amount,
                Currency = transfer.Currency,
                SourceSystem = "RTN_EVIDENCE",
                SourceTransactionId = transferId,
                Metadata = JsonSerializer.Serialize(new
                {
                    nodeId,
                    bankId,
                    acceptanceReference,
                    upstreamDigest,
                    acceptedAt = DateTime.UtcNow
                }),
                CreatedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync(ct);
            await _auditTrail.LogAsync("PostingAcceptanceAck", new
            {
                transferId,
                uetr = uetr ?? transfer.Uetr,
                nodeId,
                bankId,
                acceptanceReference,
                upstreamDigest
            });
        }
        public async Task RecordBeneficiaryCreditAsync(
            string transferId, string? koreId, string? uetr,
            string? bankReference, string? upstreamDigest,
            CancellationToken ct = default)
        {
            var transfer = await _context.TreasuryTransfers.FindAsync([transferId], ct)
                ?? throw new InvalidOperationException($"Transfer {transferId} not found");
            _context.KoreIdAnchors.Add(new Fabric.Data.Entities.KoreIdAnchorEntity
            {
                Id = Guid.NewGuid(),
                KoreId = (koreId ?? transfer.TransferId).Length > 34 ? (koreId ?? transfer.TransferId)[..34] : (koreId ?? transfer.TransferId),
                Uetr = string.IsNullOrWhiteSpace(uetr) ? transfer.Uetr : uetr,
                SettlementReference = transferId,
                AnchorType = "ACK_BENEFICIARY_CREDITED",
                AnchorStatus = "ACTIVE",
                Amount = transfer.Amount,
                Currency = transfer.Currency,
                SourceSystem = "RTN_EVIDENCE",
                SourceTransactionId = transferId,
                Metadata = JsonSerializer.Serialize(new
                {
                    bankReference,
                    upstreamDigest,
                    creditedAt = DateTime.UtcNow
                }),
                CreatedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync(ct);
            await _auditTrail.LogAsync("BeneficiaryCreditAck", new
            {
                transferId,
                uetr = uetr ?? transfer.Uetr,
                bankReference,
                upstreamDigest
            });
        }
    }
}
