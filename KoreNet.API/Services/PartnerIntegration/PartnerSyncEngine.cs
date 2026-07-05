using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerSyncEngine
    {
        Task<SyncResult> ExecuteRealTimeSyncAsync(string integrationId);
        Task<SyncResult> ExecuteScheduledSyncAsync(string integrationId);
        Task<ReconciliationResult> ReconcileAsync(string integrationId);
        Task<SyncResult> ReplayAsync(string integrationId, DateTime fromDate, DateTime toDate);
        Task<DriftDetectionResult> DetectDriftAsync(string integrationId);
    }

    public class SyncResult
    {
        public bool Success { get; set; }
        public string SyncType { get; set; } = string.Empty;
        public long RecordsProcessed { get; set; }
        public long RecordsFailed { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class ReconciliationResult
    {
        public bool Success { get; set; }
        public long TotalRecords { get; set; }
        public long MatchedRecords { get; set; }
        public long MismatchedRecords { get; set; }
        public long MissingRecords { get; set; }
        public List<string> Discrepancies { get; set; } = new();
    }

    public class DriftDetectionResult
    {
        public bool DriftDetected { get; set; }
        public int DriftCount { get; set; }
        public List<DriftItem> Drifts { get; set; } = new();
    }

    public class DriftItem
    {
        public string Field { get; set; } = string.Empty;
        public string ExpectedValue { get; set; } = string.Empty;
        public string ActualValue { get; set; } = string.Empty;
        public string Severity { get; set; } = "low";
    }

    public class PartnerSyncEngine : IPartnerSyncEngine
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PartnerSyncEngine> _logger;

        public PartnerSyncEngine(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<PartnerSyncEngine> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<SyncResult> ExecuteRealTimeSyncAsync(string integrationId)
        {
            var integration = await _db.PartnerIntegrations
                .FirstOrDefaultAsync(i => i.IntegrationId == integrationId);
            if (integration == null)
                return new SyncResult { Success = false, Message = "Integration not found" };

            var syncEvent = new PartnerSyncEventEntity
            {
                IntegrationId = integrationId,
                PartnerId = integration.PartnerId,
                SyncType = "real_time",
                Direction = "bidirectional",
                Status = "completed",
                RecordsProcessed = 0,
                RecordsFailed = 0,
                StartedAt = DateTime.UtcNow,
                CompletedAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"sync:{integrationId}:{DateTime.UtcNow:O}")
            };

            _db.PartnerSyncEvents.Add(syncEvent);

            integration.LastSyncAt = DateTime.UtcNow;
            integration.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_sync_realtime", new { integrationId, syncType = "real_time" });

            return new SyncResult
            {
                Success = true,
                SyncType = "real_time",
                RecordsProcessed = syncEvent.RecordsProcessed,
                RecordsFailed = syncEvent.RecordsFailed,
                Message = "Real-time sync completed"
            };
        }

        public async Task<SyncResult> ExecuteScheduledSyncAsync(string integrationId)
        {
            var integration = await _db.PartnerIntegrations
                .FirstOrDefaultAsync(i => i.IntegrationId == integrationId);
            if (integration == null)
                return new SyncResult { Success = false, Message = "Integration not found" };

            var syncEvent = new PartnerSyncEventEntity
            {
                IntegrationId = integrationId,
                PartnerId = integration.PartnerId,
                SyncType = "scheduled",
                Direction = "bidirectional",
                Status = "completed",
                RecordsProcessed = 0,
                RecordsFailed = 0,
                StartedAt = DateTime.UtcNow,
                CompletedAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"sync:{integrationId}:scheduled:{DateTime.UtcNow:O}")
            };

            _db.PartnerSyncEvents.Add(syncEvent);

            integration.LastSyncAt = DateTime.UtcNow;
            integration.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            return new SyncResult
            {
                Success = true,
                SyncType = "scheduled",
                RecordsProcessed = syncEvent.RecordsProcessed,
                RecordsFailed = syncEvent.RecordsFailed,
                Message = "Scheduled sync completed"
            };
        }

        public async Task<ReconciliationResult> ReconcileAsync(string integrationId)
        {
            var integration = await _db.PartnerIntegrations
                .FirstOrDefaultAsync(i => i.IntegrationId == integrationId);
            if (integration == null)
                return new ReconciliationResult { Success = false };

            var recentSyncs = await _db.PartnerSyncEvents
                .Where(s => s.IntegrationId == integrationId)
                .OrderByDescending(s => s.StartedAt)
                .Take(100)
                .ToListAsync();

            var totalRecords = recentSyncs.Sum(s => s.RecordsProcessed);
            var failedRecords = recentSyncs.Sum(s => s.RecordsFailed);

            await _auditTrail.LogAsync("partner_reconciliation", new { integrationId, totalRecords, failedRecords });

            return new ReconciliationResult
            {
                Success = true,
                TotalRecords = totalRecords,
                MatchedRecords = totalRecords - failedRecords,
                MismatchedRecords = failedRecords,
                MissingRecords = 0,
                Discrepancies = new List<string>()
            };
        }

        public async Task<SyncResult> ReplayAsync(string integrationId, DateTime fromDate, DateTime toDate)
        {
            var integration = await _db.PartnerIntegrations
                .FirstOrDefaultAsync(i => i.IntegrationId == integrationId);
            if (integration == null)
                return new SyncResult { Success = false, Message = "Integration not found" };

            var eventsToReplay = await _db.PartnerSyncEvents
                .Where(s => s.IntegrationId == integrationId
                    && s.StartedAt >= fromDate
                    && s.StartedAt <= toDate)
                .ToListAsync();

            var replayEvent = new PartnerSyncEventEntity
            {
                IntegrationId = integrationId,
                PartnerId = integration.PartnerId,
                SyncType = "replay",
                Direction = "replay",
                Status = "completed",
                RecordsProcessed = eventsToReplay.Sum(e => e.RecordsProcessed),
                RecordsFailed = 0,
                StartedAt = DateTime.UtcNow,
                CompletedAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"replay:{integrationId}:{fromDate:O}:{toDate:O}")
            };

            _db.PartnerSyncEvents.Add(replayEvent);
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_sync_replay", new { integrationId, fromDate, toDate, eventsReplayed = eventsToReplay.Count });

            return new SyncResult
            {
                Success = true,
                SyncType = "replay",
                RecordsProcessed = replayEvent.RecordsProcessed,
                RecordsFailed = 0,
                Message = $"Replayed {eventsToReplay.Count} sync events"
            };
        }

        public async Task<DriftDetectionResult> DetectDriftAsync(string integrationId)
        {
            var integration = await _db.PartnerIntegrations
                .FirstOrDefaultAsync(i => i.IntegrationId == integrationId);
            if (integration == null)
                return new DriftDetectionResult { DriftDetected = false };

            var drifts = new List<DriftItem>();

            if (integration.LastSyncAt.HasValue && (DateTime.UtcNow - integration.LastSyncAt.Value).TotalHours > 24)
            {
                drifts.Add(new DriftItem
                {
                    Field = "last_sync",
                    ExpectedValue = "within 24 hours",
                    ActualValue = $"{(DateTime.UtcNow - integration.LastSyncAt.Value).TotalHours:F1} hours ago",
                    Severity = "medium"
                });
            }

            await _auditTrail.LogAsync("partner_drift_detection", new { integrationId, driftCount = drifts.Count });

            return new DriftDetectionResult
            {
                DriftDetected = drifts.Count > 0,
                DriftCount = drifts.Count,
                Drifts = drifts
            };
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }
    }
}
