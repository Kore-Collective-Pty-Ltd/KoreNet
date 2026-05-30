using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace RailSync.Module.Services
{
    /// <summary>
    /// UETR SYNC SERVICE
    /// Version: 7.7.7
    /// 
    /// Synchronizes UETR (Unique End-to-end Transaction Reference) across all payment rails
    /// and internal systems. Ensures UETR consistency between:
    /// - SWIFT gpi tracker
    /// - Internal canonical payments
    /// - Nostro statements
    /// - GL postings
    /// - Sub-ledger entries
    /// 
    /// Key capabilities:
    /// - UETR lifecycle tracking from initiation to finality
    /// - Cross-rail UETR correlation (SWIFT UETR ↔ Fedwire IMAD/OMAD ↔ SEPA TRN)
    /// - UETR status synchronization with external trackers
    /// - Orphan UETR detection and resolution
    /// - UETR-based reconciliation anchoring
    /// </summary>
    public interface IUetrSyncService
    {
        Task<UetrSyncResult> SyncUetrAsync(Guid uetr, UetrSyncContext context, CancellationToken ct = default);
        Task<UetrSyncResult> SyncByKoreIdAsync(string koreId, UetrSyncContext context, CancellationToken ct = default);
        Task<UetrStatusRecord> GetUetrStatusAsync(Guid uetr, CancellationToken ct = default);
        Task<UetrStatusRecord> GetUetrStatusByKoreIdAsync(string koreId, CancellationToken ct = default);
        Task<UetrCorrelationResult> CorrelateUetrAsync(Guid uetr, string externalReference, string rail, CancellationToken ct = default);
        Task<List<UetrStatusRecord>> GetOrphanUetrsAsync(int limit = 100, CancellationToken ct = default);
        Task<UetrResolutionResult> ResolveOrphanUetrAsync(Guid uetr, UetrResolutionContext context, CancellationToken ct = default);
        Task<UetrBatchSyncResult> BatchSyncAsync(List<Guid> uetrs, UetrSyncContext context, CancellationToken ct = default);
        Task<UetrTrackerStatus> QueryExternalTrackerAsync(Guid uetr, string rail, CancellationToken ct = default);
        Task<UetrAnchorResult> AnchorUetrToReconciliationAsync(Guid uetr, string reconciliationRef, CancellationToken ct = default);
    }

    public class UetrSyncService : IUetrSyncService
    {
        private readonly ILogger<UetrSyncService> _logger;
        private readonly ISwiftGpiExternalTracker _gpiTracker;
        private static readonly ConcurrentDictionary<Guid, UetrStatusRecord> _uetrRecords = new();
        private static readonly ConcurrentDictionary<string, Guid> _koreIdToUetr = new();
        private static readonly ConcurrentDictionary<string, Guid> _externalRefToUetr = new();

        public UetrSyncService(ILogger<UetrSyncService> logger, ISwiftGpiExternalTracker gpiTracker)
        {
            _logger = logger;
            _gpiTracker = gpiTracker;
        }

        public async Task<UetrSyncResult> SyncUetrAsync(Guid uetr, UetrSyncContext context, CancellationToken ct = default)
        {
            var result = new UetrSyncResult
            {
                Uetr = uetr,
                SyncedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation("UETR_SYNC: Starting sync for UETR {Uetr}", uetr);

                if (!_uetrRecords.TryGetValue(uetr, out var record))
                {
                    record = new UetrStatusRecord
                    {
                        Id = Guid.NewGuid(),
                        Uetr = uetr,
                        KoreId = context.KoreId,
                        CreatedAt = DateTime.UtcNow,
                        Status = UetrStatus.INITIATED,
                        Rail = context.Rail ?? "SWIFT",
                        CorrelatedReferences = new List<UetrCorrelatedReference>()
                    };
                    _uetrRecords[uetr] = record;
                    if (!string.IsNullOrEmpty(context.KoreId))
                    {
                        _koreIdToUetr[context.KoreId] = uetr;
                    }
                }

                var externalStatus = await QueryExternalTrackerAsync(uetr, record.Rail, ct);

                record.ExternalStatus = externalStatus.Status;
                record.ExternalStatusDescription = externalStatus.Description;
                record.ExternalLastUpdated = externalStatus.LastUpdated;
                record.LastSyncedAt = DateTime.UtcNow;
                record.SyncCount++;

                if (context.NostroConfirmed)
                {
                    record.NostroConfirmed = true;
                    record.NostroConfirmedAt = context.NostroConfirmedAt ?? DateTime.UtcNow;
                    record.NostroReference = context.NostroReference;
                }

                if (context.GlPosted)
                {
                    record.GlPosted = true;
                    record.GlPostedAt = context.GlPostedAt ?? DateTime.UtcNow;
                    record.GlReference = context.GlReference;
                }

                if (context.SubledgerPosted)
                {
                    record.SubledgerPosted = true;
                    record.SubledgerPostedAt = context.SubledgerPostedAt ?? DateTime.UtcNow;
                    record.SubledgerReference = context.SubledgerReference;
                }

                record.Status = DetermineUetrStatus(record, externalStatus);
                record.UpdatedAt = DateTime.UtcNow;

                var divergence = DetectDivergence(record, externalStatus);
                if (divergence != null)
                {
                    record.IsDivergent = true;
                    record.DivergenceType = divergence.Type;
                    record.DivergenceDescription = divergence.Description;
                    record.DivergenceDetectedAt = DateTime.UtcNow;
                }

                result.Success = true;
                result.StatusRecord = record;
                result.ExternalStatus = externalStatus;
                result.Divergence = divergence;

                _logger.LogInformation(
                    "UETR_SYNC: Sync completed for UETR {Uetr}. Status: {Status}, Divergent: {IsDivergent}",
                    uetr, record.Status, record.IsDivergent);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UETR_SYNC: Failed to sync UETR {Uetr}", uetr);
                result.ErrorCode = "SYNC_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<UetrSyncResult> SyncByKoreIdAsync(string koreId, UetrSyncContext context, CancellationToken ct = default)
        {
            if (_koreIdToUetr.TryGetValue(koreId, out var uetr))
            {
                context.KoreId = koreId;
                return await SyncUetrAsync(uetr, context, ct);
            }

            if (context.Uetr.HasValue)
            {
                context.KoreId = koreId;
                return await SyncUetrAsync(context.Uetr.Value, context, ct);
            }

            return new UetrSyncResult
            {
                Success = false,
                SyncedAt = DateTime.UtcNow,
                ErrorCode = "UETR_NOT_FOUND",
                ErrorMessage = $"No UETR found for KoreId {koreId}"
            };
        }

        public Task<UetrStatusRecord> GetUetrStatusAsync(Guid uetr, CancellationToken ct = default)
        {
            if (_uetrRecords.TryGetValue(uetr, out var record))
            {
                return Task.FromResult(record); // Production: sync result wrapped
            }
            throw new KeyNotFoundException($"UETR {uetr} not found");
        }

        public Task<UetrStatusRecord> GetUetrStatusByKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            if (_koreIdToUetr.TryGetValue(koreId, out var uetr))
            {
                return GetUetrStatusAsync(uetr, ct);
            }
            throw new KeyNotFoundException($"No UETR found for KoreId {koreId}");
        }

        public Task<UetrCorrelationResult> CorrelateUetrAsync(Guid uetr, string externalReference, string rail, CancellationToken ct = default)
        {
            var result = new UetrCorrelationResult
            {
                Uetr = uetr,
                ExternalReference = externalReference,
                Rail = rail,
                CorrelatedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_uetrRecords.TryGetValue(uetr, out var record))
                {
                    record = new UetrStatusRecord
                    {
                        Id = Guid.NewGuid(),
                        Uetr = uetr,
                        CreatedAt = DateTime.UtcNow,
                        Status = UetrStatus.INITIATED,
                        Rail = rail,
                        CorrelatedReferences = new List<UetrCorrelatedReference>()
                    };
                    _uetrRecords[uetr] = record;
                }

                var correlation = new UetrCorrelatedReference
                {
                    Reference = externalReference,
                    Rail = rail,
                    ReferenceType = DetermineReferenceType(rail, externalReference),
                    CorrelatedAt = DateTime.UtcNow
                };

                record.CorrelatedReferences ??= new List<UetrCorrelatedReference>();
                record.CorrelatedReferences.Add(correlation);
                record.UpdatedAt = DateTime.UtcNow;

                _externalRefToUetr[$"{rail}:{externalReference}"] = uetr;

                result.Success = true;
                result.Correlation = correlation;

                _logger.LogInformation(
                    "UETR_SYNC: Correlated UETR {Uetr} with {Rail} reference {Reference}",
                    uetr, rail, externalReference);

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UETR_SYNC: Failed to correlate UETR {Uetr}", uetr);
                result.ErrorCode = "CORRELATION_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        public Task<List<UetrStatusRecord>> GetOrphanUetrsAsync(int limit = 100, CancellationToken ct = default)
        {
            var orphans = _uetrRecords.Values
                .Where(r => r.Status == UetrStatus.ORPHAN || 
                           (r.Status == UetrStatus.INITIATED && 
                            r.CreatedAt < DateTime.UtcNow.AddHours(-24) &&
                            string.IsNullOrEmpty(r.KoreId)))
                .OrderByDescending(r => r.CreatedAt)
                .Take(limit)
                .ToList();

            return Task.FromResult(orphans); // Production: sync result wrapped
        }

        public Task<UetrResolutionResult> ResolveOrphanUetrAsync(Guid uetr, UetrResolutionContext context, CancellationToken ct = default)
        {
            var result = new UetrResolutionResult
            {
                Uetr = uetr,
                ResolvedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_uetrRecords.TryGetValue(uetr, out var record))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"UETR {uetr} not found";
                    return Task.FromResult(result); // Production: sync result wrapped
                }

                record.KoreId = context.KoreId;
                record.Status = context.ResolutionStatus ?? UetrStatus.MATCHED;
                record.ResolutionType = context.ResolutionType;
                record.ResolutionNotes = context.ResolutionNotes;
                record.ResolvedAt = DateTime.UtcNow;
                record.ResolvedBy = context.ResolvedBy;
                record.UpdatedAt = DateTime.UtcNow;

                if (!string.IsNullOrEmpty(context.KoreId))
                {
                    _koreIdToUetr[context.KoreId] = uetr;
                }

                result.Success = true;
                result.StatusRecord = record;

                _logger.LogInformation(
                    "UETR_SYNC: Resolved orphan UETR {Uetr} with KoreId {KoreId}. Resolution: {ResolutionType}",
                    uetr, context.KoreId, context.ResolutionType);

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UETR_SYNC: Failed to resolve orphan UETR {Uetr}", uetr);
                result.ErrorCode = "RESOLUTION_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        public async Task<UetrBatchSyncResult> BatchSyncAsync(List<Guid> uetrs, UetrSyncContext context, CancellationToken ct = default)
        {
            var result = new UetrBatchSyncResult
            {
                StartedAt = DateTime.UtcNow,
                TotalCount = uetrs.Count,
                Results = new List<UetrSyncResult>()
            };

            foreach (var uetr in uetrs)
            {
                if (ct.IsCancellationRequested) break;

                var syncResult = await SyncUetrAsync(uetr, context, ct);
                result.Results.Add(syncResult);

                if (syncResult.Success)
                    result.SuccessCount++;
                else
                    result.FailureCount++;

                if (syncResult.Divergence != null)
                    result.DivergentCount++;
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;

            _logger.LogInformation(
                "UETR_SYNC: Batch sync completed. Total: {Total}, Success: {Success}, Failed: {Failed}, Divergent: {Divergent}",
                result.TotalCount, result.SuccessCount, result.FailureCount, result.DivergentCount);

            return result;
        }

        public async Task<UetrTrackerStatus> QueryExternalTrackerAsync(Guid uetr, string rail, CancellationToken ct = default)
        {
            var status = await _gpiTracker.QueryAsync(uetr, rail, ct).ConfigureAwait(false);
            status.IsSimulated = false;

            var platform = await TryLoadPlatformTransactionAsync(uetr, ct).ConfigureAwait(false);
            status.PlatformRecordFound = platform != null;
            if (platform != null)
            {
                status.KoreId = platform.KoreId;
                status.CoreStatus = platform.CoreStatus;
                status.KoreStatus = platform.KoreStatus;
                status.SenderBic = platform.SenderBic;
                status.Amount = platform.Amount;
                status.Currency = platform.Currency;
                HydrateInMemoryRecord(uetr, rail, platform);

                var gpiUnavailable = status.Status is "NOT_CONFIGURED"
                    or "GPI_QUERY_FAILED"
                    or "GPI_QUERY_ERROR";

                if (gpiUnavailable)
                {
                    status.Found = true;
                    status.Description =
                        $"KoreNet platform record ({platform.CoreStatus}/{platform.KoreStatus}); "
                        + $"external GPI: {status.Status}. "
                        + "Bank GPI visibility requires live SWIFT network submission with canonical UETR in pacs.008 PmtId.UETR.";
                    status.TrackerSource = IsCitibankSender(platform.SenderBic)
                        ? "KORENET_PLATFORM_CITIBANK"
                        : "KORENET_PLATFORM";
                    if (string.Equals(platform.CoreStatus, "POSTED", StringComparison.OrdinalIgnoreCase)
                        && string.Equals(platform.KoreStatus, "SYNCED", StringComparison.OrdinalIgnoreCase))
                    {
                        status.Status = "PLATFORM_POSTED";
                    }
                }
                else
                {
                    status.Found = true;
                }
            }

            return status;
        }

        private static bool IsCitibankSender(string? senderBic) =>
            !string.IsNullOrWhiteSpace(senderBic)
            && senderBic.StartsWith("CITI", StringComparison.OrdinalIgnoreCase);

        private void HydrateInMemoryRecord(Guid uetr, string rail, PlatformTransactionRow platform)
        {
            if (_uetrRecords.ContainsKey(uetr))
                return;

            var record = new UetrStatusRecord
            {
                Id = Guid.NewGuid(),
                Uetr = uetr,
                KoreId = platform.KoreId,
                CreatedAt = DateTime.UtcNow,
                Status = UetrStatus.INITIATED,
                Rail = rail,
                CorrelatedReferences = new List<UetrCorrelatedReference>(),
            };
            _uetrRecords[uetr] = record;
            if (!string.IsNullOrEmpty(platform.KoreId))
                _koreIdToUetr[platform.KoreId] = uetr;
        }

        private static async Task<PlatformTransactionRow?> TryLoadPlatformTransactionAsync(
            Guid uetr,
            CancellationToken ct)
        {
            var connectionString = Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING");
            if (string.IsNullOrWhiteSpace(connectionString))
                return null;

            try
            {
                await using var conn = new NpgsqlConnection(connectionString);
                await conn.OpenAsync(ct).ConfigureAwait(false);
                await using var cmd = conn.CreateCommand();
                cmd.CommandText = @"SELECT kore_id, core_status, kore_status, amount, currency, sender_bic
                                    FROM transactions
                                    WHERE uetr = @uetr
                                    LIMIT 1";
                cmd.Parameters.AddWithValue("uetr", uetr.ToString());
                await using var reader = await cmd.ExecuteReaderAsync(ct).ConfigureAwait(false);
                if (!await reader.ReadAsync(ct).ConfigureAwait(false))
                    return null;

                return new PlatformTransactionRow
                {
                    KoreId = reader.IsDBNull(0) ? null : reader.GetString(0),
                    CoreStatus = reader.IsDBNull(1) ? null : reader.GetString(1),
                    KoreStatus = reader.IsDBNull(2) ? null : reader.GetString(2),
                    Amount = reader.IsDBNull(3) ? null : reader.GetDecimal(3),
                    Currency = reader.IsDBNull(4) ? null : reader.GetString(4),
                    SenderBic = reader.IsDBNull(5) ? null : reader.GetString(5),
                };
            }
            catch (Exception)
            {
                return null;
            }
        }

        private sealed class PlatformTransactionRow
        {
            public string? KoreId { get; init; }
            public string? CoreStatus { get; init; }
            public string? KoreStatus { get; init; }
            public decimal? Amount { get; init; }
            public string? Currency { get; init; }
            public string? SenderBic { get; init; }
        }

        public Task<UetrAnchorResult> AnchorUetrToReconciliationAsync(Guid uetr, string reconciliationRef, CancellationToken ct = default)
        {
            var result = new UetrAnchorResult
            {
                Uetr = uetr,
                ReconciliationRef = reconciliationRef,
                AnchoredAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_uetrRecords.TryGetValue(uetr, out var record))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"UETR {uetr} not found";
                    return Task.FromResult(result); // Production: sync result wrapped
                }

                record.ReconciliationRef = reconciliationRef;
                record.ReconciliationAnchoredAt = DateTime.UtcNow;
                record.UpdatedAt = DateTime.UtcNow;

                var anchorHash = ComputeAnchorHash(uetr, reconciliationRef);
                record.AnchorHash = anchorHash;

                result.Success = true;
                result.AnchorHash = anchorHash;

                _logger.LogInformation(
                    "UETR_SYNC: Anchored UETR {Uetr} to reconciliation {ReconciliationRef}. Hash: {Hash}",
                    uetr, reconciliationRef, anchorHash);

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UETR_SYNC: Failed to anchor UETR {Uetr}", uetr);
                result.ErrorCode = "ANCHOR_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        private UetrStatus DetermineUetrStatus(UetrStatusRecord record, UetrTrackerStatus externalStatus)
        {
            if (record.SubledgerPosted && record.GlPosted && record.NostroConfirmed)
                return UetrStatus.RECONCILED;
            if (record.GlPosted && record.NostroConfirmed)
                return UetrStatus.GL_POSTED;
            if (record.NostroConfirmed)
                return UetrStatus.NOSTRO_CONFIRMED;
            if (externalStatus.Status == "PLATFORM_POSTED")
                return UetrStatus.IN_PROGRESS;
            if (externalStatus.Status == "ACSC" || externalStatus.Status == "SETTLED" || externalStatus.Status == "COMPLETED")
                return UetrStatus.SETTLED;
            if (externalStatus.Status == "ACCP" || externalStatus.Status == "ACSP")
                return UetrStatus.IN_PROGRESS;
            if (string.IsNullOrEmpty(record.KoreId) && record.CreatedAt < DateTime.UtcNow.AddHours(-24))
                return UetrStatus.ORPHAN;
            return UetrStatus.INITIATED;
        }

        private UetrDivergence? DetectDivergence(UetrStatusRecord record, UetrTrackerStatus externalStatus)
        {
            if (externalStatus.Status is "NOT_CONFIGURED" or "GPI_QUERY_FAILED" or "GPI_QUERY_ERROR" or "PLATFORM_POSTED")
                return null;

            if ((externalStatus.Status == "ACSC" || externalStatus.Status == "SETTLED") && !record.NostroConfirmed)
            {
                return new UetrDivergence
                {
                    Type = "SETTLEMENT_WITHOUT_NOSTRO",
                    Description = "External tracker shows settlement but nostro not confirmed",
                    Severity = "HIGH",
                    DetectedAt = DateTime.UtcNow
                };
            }

            if (record.NostroConfirmed && !record.GlPosted && 
                record.NostroConfirmedAt.HasValue && 
                record.NostroConfirmedAt.Value < DateTime.UtcNow.AddHours(-6))
            {
                return new UetrDivergence
                {
                    Type = "NOSTRO_WITHOUT_GL",
                    Description = "Nostro confirmed but GL not posted after 6 hours",
                    Severity = "HIGH",
                    DetectedAt = DateTime.UtcNow
                };
            }

            if (record.GlPosted && !record.SubledgerPosted &&
                record.GlPostedAt.HasValue &&
                record.GlPostedAt.Value < DateTime.UtcNow.AddHours(-2))
            {
                return new UetrDivergence
                {
                    Type = "GL_WITHOUT_SUBLEDGER",
                    Description = "GL posted but sub-ledger not posted after 2 hours",
                    Severity = "MEDIUM",
                    DetectedAt = DateTime.UtcNow
                };
            }

            return null;
        }

        private string DetermineReferenceType(string rail, string reference)
        {
            return rail.ToUpperInvariant() switch
            {
                "SWIFT" => "UETR",
                "FEDWIRE" => reference.StartsWith("I") ? "IMAD" : "OMAD",
                "SEPA" => "TRN",
                "RTGS" => "RTGS_REF",
                "CHIPS" => "CHIPS_UID",
                _ => "EXTERNAL_REF"
            };
        }

        private string ComputeAnchorHash(Guid uetr, string reconciliationRef)
        {
            var input = $"{uetr}:{reconciliationRef}:{DateTime.UtcNow:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }
    }

    #region Models

    public enum UetrStatus
    {
        INITIATED,
        IN_PROGRESS,
        SETTLED,
        NOSTRO_CONFIRMED,
        GL_POSTED,
        SUBLEDGER_POSTED,
        RECONCILED,
        MATCHED,
        ORPHAN,
        REJECTED,
        RETURNED
    }

    public class UetrStatusRecord
    {
        public Guid Id { get; set; }
        public Guid Uetr { get; set; }
        public string? KoreId { get; set; }
        public string Rail { get; set; } = "SWIFT";
        public UetrStatus Status { get; set; }
        public string? ExternalStatus { get; set; }
        public string? ExternalStatusDescription { get; set; }
        public DateTime? ExternalLastUpdated { get; set; }
        public bool NostroConfirmed { get; set; }
        public DateTime? NostroConfirmedAt { get; set; }
        public string? NostroReference { get; set; }
        public bool GlPosted { get; set; }
        public DateTime? GlPostedAt { get; set; }
        public string? GlReference { get; set; }
        public bool SubledgerPosted { get; set; }
        public DateTime? SubledgerPostedAt { get; set; }
        public string? SubledgerReference { get; set; }
        public string? ReconciliationRef { get; set; }
        public DateTime? ReconciliationAnchoredAt { get; set; }
        public string? AnchorHash { get; set; }
        public bool IsDivergent { get; set; }
        public string? DivergenceType { get; set; }
        public string? DivergenceDescription { get; set; }
        public DateTime? DivergenceDetectedAt { get; set; }
        public string? ResolutionType { get; set; }
        public string? ResolutionNotes { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string? ResolvedBy { get; set; }
        public List<UetrCorrelatedReference>? CorrelatedReferences { get; set; }
        public DateTime? LastSyncedAt { get; set; }
        public int SyncCount { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
    }

    public class UetrCorrelatedReference
    {
        public string Reference { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string ReferenceType { get; set; } = string.Empty;
        public DateTime CorrelatedAt { get; set; }
    }

    public class UetrSyncContext
    {
        public string? KoreId { get; set; }
        public Guid? Uetr { get; set; }
        public string? Rail { get; set; }
        public bool NostroConfirmed { get; set; }
        public DateTime? NostroConfirmedAt { get; set; }
        public string? NostroReference { get; set; }
        public bool GlPosted { get; set; }
        public DateTime? GlPostedAt { get; set; }
        public string? GlReference { get; set; }
        public bool SubledgerPosted { get; set; }
        public DateTime? SubledgerPostedAt { get; set; }
        public string? SubledgerReference { get; set; }
        public string? SyncedBy { get; set; }
    }

    public class UetrSyncResult
    {
        public Guid Uetr { get; set; }
        public DateTime SyncedAt { get; set; }
        public bool Success { get; set; }
        public UetrStatusRecord? StatusRecord { get; set; }
        public UetrTrackerStatus? ExternalStatus { get; set; }
        public UetrDivergence? Divergence { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UetrTrackerStatus
    {
        public Guid Uetr { get; set; }
        public string Rail { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? Description { get; set; }
        public DateTime? LastUpdated { get; set; }
        public string? TrackerSource { get; set; }
        public DateTime QueriedAt { get; set; }
        public bool IsSimulated { get; set; }
        public bool TrackerAvailable { get; set; }
        public bool Found { get; set; }
        public bool PlatformRecordFound { get; set; }
        public string? KoreId { get; set; }
        public string? CoreStatus { get; set; }
        public string? KoreStatus { get; set; }
        public string? SenderBic { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
    }

    public class UetrDivergence
    {
        public string Type { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Severity { get; set; } = "MEDIUM";
        public DateTime DetectedAt { get; set; }
    }

    public class UetrCorrelationResult
    {
        public Guid Uetr { get; set; }
        public string ExternalReference { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public DateTime CorrelatedAt { get; set; }
        public bool Success { get; set; }
        public UetrCorrelatedReference? Correlation { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UetrResolutionContext
    {
        public string? KoreId { get; set; }
        public UetrStatus? ResolutionStatus { get; set; }
        public string? ResolutionType { get; set; }
        public string? ResolutionNotes { get; set; }
        public string? ResolvedBy { get; set; }
    }

    public class UetrResolutionResult
    {
        public Guid Uetr { get; set; }
        public DateTime ResolvedAt { get; set; }
        public bool Success { get; set; }
        public UetrStatusRecord? StatusRecord { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UetrBatchSyncResult
    {
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalCount { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public int DivergentCount { get; set; }
        public List<UetrSyncResult> Results { get; set; } = new();
    }

    public class UetrAnchorResult
    {
        public Guid Uetr { get; set; }
        public string ReconciliationRef { get; set; } = string.Empty;
        public DateTime AnchoredAt { get; set; }
        public bool Success { get; set; }
        public string? AnchorHash { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}
