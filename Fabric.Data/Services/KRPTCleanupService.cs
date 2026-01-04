using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Common.Fabric.Audit;

namespace Fabric.Data.Services
{
    public interface IKRPTCleanupService
    {
        Task<KRPTCleanupResult> ExecuteCleanupAsync(KRPTCleanupRequest request, CancellationToken ct = default);
        Task<KRPTCleanupPreviewResult> PreviewCleanupAsync(KRPTCleanupRequest request, CancellationToken ct = default);
        Task<KRPTCleanupExportResult> ExportBeforeArchivalAsync(string cleanupJobId, CancellationToken ct = default);
        Task<List<KRPTTriggerEntity>> GetStaleTriggers(int staleDays, CancellationToken ct = default);
        Task<List<KRPTEventEntity>> GetStaleEvents(int staleDays, CancellationToken ct = default);
        Task<List<KRPTQueueEntity>> GetStaleQueueItems(int staleDays, CancellationToken ct = default);
    }

    public class KRPTCleanupService : IKRPTCleanupService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<KRPTCleanupService> _logger;

        private static readonly HashSet<string> HighTrustRoles = new(StringComparer.OrdinalIgnoreCase)
        {
            "SentinelSupervisor",
            "SentinelAdmin",
            "SystemAdministrator",
            "CEO",
            "CTO",
            "ComplianceOfficer"
        };

        public KRPTCleanupService(
            FabricDbContext dbContext,
            IAuditTrail auditTrail,
            ILogger<KRPTCleanupService> logger)
        {
            _dbContext = dbContext;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<KRPTCleanupResult> ExecuteCleanupAsync(KRPTCleanupRequest request, CancellationToken ct = default)
        {
            var result = new KRPTCleanupResult
            {
                CleanupJobId = $"CLEANUP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}",
                StartedAt = DateTime.UtcNow,
                IsDryRun = request.DryRun,
                RequestedBy = request.RequestedBy,
                RequestedByRole = request.RequestedByRole
            };

            try
            {
                _logger.LogInformation("Starting KRPT cleanup job {CleanupJobId} (DryRun: {DryRun})",
                    result.CleanupJobId, request.DryRun);

                if (!HighTrustRoles.Contains(request.RequestedByRole))
                {
                    result.Success = false;
                    result.ErrorMessage = $"KRPT cleanup requires high-trust role. Current role '{request.RequestedByRole}' is not authorized. Required roles: {string.Join(", ", HighTrustRoles)}";
                    return result;
                }

                if (!request.DryRun)
                {
                    var exportResult = await ExportBeforeArchivalAsync(result.CleanupJobId, ct);
                    result.ExportPath = exportResult.ExportPath;
                    result.ExportedRecordCount = exportResult.TotalRecords;
                }

                var staleTriggers = await GetStaleTriggers(request.StaleDays, ct);
                var staleEvents = await GetStaleEvents(request.StaleDays, ct);
                var staleQueueItems = await GetStaleQueueItems(request.StaleDays, ct);

                result.TriggersIdentified = staleTriggers.Count;
                result.EventsIdentified = staleEvents.Count;
                result.QueueItemsIdentified = staleQueueItems.Count;

                if (request.DryRun)
                {
                    result.Success = true;
                    result.Message = $"DRY RUN: Would archive {staleTriggers.Count} triggers, {staleEvents.Count} events, {staleQueueItems.Count} queue items";
                    result.CompletedAt = DateTime.UtcNow;

                    await _auditTrail.LogAsync("KRPTCleanupDryRun", new
                    {
                        result.CleanupJobId,
                        result.TriggersIdentified,
                        result.EventsIdentified,
                        result.QueueItemsIdentified,
                        request.StaleDays,
                        request.RequestedBy
                    });

                    return result;
                }

                result.TriggersArchived = await ArchiveTriggersAsync(staleTriggers, result.CleanupJobId, request.RequestedBy, request.RequestedByRole, ct);
                result.EventsArchived = await ArchiveEventsAsync(staleEvents, result.CleanupJobId, request.RequestedBy, request.RequestedByRole, ct);
                result.QueueItemsArchived = await ArchiveQueueItemsAsync(staleQueueItems, result.CleanupJobId, request.RequestedBy, request.RequestedByRole, ct);

                result.Success = true;
                result.Message = $"Successfully archived {result.TriggersArchived} triggers, {result.EventsArchived} events, {result.QueueItemsArchived} queue items";
                result.CompletedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("KRPTCleanupCompleted", new
                {
                    result.CleanupJobId,
                    result.TriggersArchived,
                    result.EventsArchived,
                    result.QueueItemsArchived,
                    result.ExportPath,
                    request.StaleDays,
                    request.RequestedBy,
                    duration = result.Duration.TotalSeconds
                });

                _logger.LogInformation("KRPT cleanup job {CleanupJobId} completed successfully in {Duration}ms",
                    result.CleanupJobId, result.Duration.TotalMilliseconds);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KRPT cleanup job {CleanupJobId} failed", result.CleanupJobId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("KRPTCleanupFailed", new
                {
                    result.CleanupJobId,
                    error = ex.Message,
                    request.RequestedBy
                });

                return result;
            }
        }

        public async Task<KRPTCleanupPreviewResult> PreviewCleanupAsync(KRPTCleanupRequest request, CancellationToken ct = default)
        {
            var result = new KRPTCleanupPreviewResult
            {
                PreviewTime = DateTime.UtcNow,
                StaleDays = request.StaleDays
            };

            try
            {
                var staleTriggers = await GetStaleTriggers(request.StaleDays, ct);
                var staleEvents = await GetStaleEvents(request.StaleDays, ct);
                var staleQueueItems = await GetStaleQueueItems(request.StaleDays, ct);

                result.StaleTriggers = staleTriggers.Select(t => new KRPTTriggerPreview
                {
                    TriggerId = t.TriggerId,
                    Name = t.Name,
                    TriggerType = t.TriggerType,
                    VaultId = t.VaultId,
                    EnvironmentId = t.EnvironmentId,
                    IncidentId = t.IncidentId,
                    SentinelOperatorId = t.SentinelOperatorId,
                    CreatedAt = t.CreatedAt,
                    LastFiredAt = t.LastFiredAt,
                    StaleReason = DetermineStaleReason(t)
                }).ToList();

                result.StaleEvents = staleEvents.Select(e => new KRPTEventPreview
                {
                    EventId = e.EventId,
                    TriggerId = e.TriggerId,
                    EventType = e.EventType,
                    VaultId = e.VaultId,
                    IncidentId = e.IncidentId,
                    SentinelOperatorId = e.SentinelOperatorId,
                    RaisedAtUtc = e.RaisedAtUtc,
                    Status = e.Status,
                    StaleReason = DetermineStaleReason(e)
                }).ToList();

                result.StaleQueueItems = staleQueueItems.Select(q => new KRPTQueueItemPreview
                {
                    QueueItemId = q.QueueItemId,
                    TriggerId = q.TriggerId,
                    ActionType = q.ActionType,
                    VaultId = q.VaultId,
                    SentinelOperatorId = q.SentinelOperatorId,
                    ScheduledAt = q.ScheduledAt,
                    Status = q.Status,
                    StaleReason = DetermineStaleReason(q)
                }).ToList();

                result.TotalTriggersToArchive = staleTriggers.Count;
                result.TotalEventsToArchive = staleEvents.Count;
                result.TotalQueueItemsToArchive = staleQueueItems.Count;
                result.Success = true;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KRPT cleanup preview failed");
                result.Success = false;
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<KRPTCleanupExportResult> ExportBeforeArchivalAsync(string cleanupJobId, CancellationToken ct = default)
        {
            var result = new KRPTCleanupExportResult
            {
                CleanupJobId = cleanupJobId,
                ExportTime = DateTime.UtcNow
            };

            try
            {
                var triggers = await _dbContext.KRPTTriggers.Where(t => !t.IsArchived).ToListAsync(ct);
                var events = await _dbContext.KRPTEvents.Where(e => !e.IsArchived).ToListAsync(ct);
                var queueItems = await _dbContext.KRPTQueue.Where(q => !q.IsArchived).ToListAsync(ct);

                var exportData = new KRPTExportData
                {
                    ExportTime = DateTime.UtcNow,
                    CleanupJobId = cleanupJobId,
                    Triggers = triggers,
                    Events = events,
                    QueueItems = queueItems
                };

                var exportJson = JsonSerializer.Serialize(exportData, new JsonSerializerOptions
                {
                    WriteIndented = true
                });

                result.ExportPath = $"/var/log/korenet/krpt-exports/{cleanupJobId}-export.json";
                result.ExportData = exportJson;
                result.TotalRecords = triggers.Count + events.Count + queueItems.Count;
                result.TriggersExported = triggers.Count;
                result.EventsExported = events.Count;
                result.QueueItemsExported = queueItems.Count;
                result.Success = true;

                await _auditTrail.LogAsync("KRPTExportCreated", new
                {
                    cleanupJobId,
                    result.ExportPath,
                    result.TotalRecords
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KRPT export failed for cleanup job {CleanupJobId}", cleanupJobId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<List<KRPTTriggerEntity>> GetStaleTriggers(int staleDays, CancellationToken ct = default)
        {
            var cutoffDate = DateTime.UtcNow.AddDays(-staleDays);

            var staleTriggers = await _dbContext.KRPTTriggers
                .Where(t => !t.IsArchived)
                .Where(t =>
                    (t.CreatedAt < cutoffDate && t.IncidentId == null) ||
                    (t.LastFiredAt == null && t.CreatedAt < cutoffDate) ||
                    (t.LastFiredAt != null && t.LastFiredAt < cutoffDate && t.IncidentId == null))
                .ToListAsync(ct);

            var decommissionedVaultTriggers = await _dbContext.KRPTTriggers
                .Where(t => !t.IsArchived && t.VaultId != null)
                .Where(t => !_dbContext.Vaults.Any(v => v.Id == t.VaultId))
                .ToListAsync(ct);

            var orphanedOperatorTriggers = await _dbContext.KRPTTriggers
                .Where(t => !t.IsArchived && t.SentinelOperatorId != null)
                .Where(t => !_dbContext.SentinelOperators.Any(s => s.OperatorId == t.SentinelOperatorId && s.IsActive))
                .ToListAsync(ct);

            var allStaleTriggers = staleTriggers
                .Union(decommissionedVaultTriggers)
                .Union(orphanedOperatorTriggers)
                .DistinctBy(t => t.Id)
                .ToList();

            return allStaleTriggers;
        }

        public async Task<List<KRPTEventEntity>> GetStaleEvents(int staleDays, CancellationToken ct = default)
        {
            var cutoffDate = DateTime.UtcNow.AddDays(-staleDays);

            var staleEvents = await _dbContext.KRPTEvents
                .Where(e => !e.IsArchived)
                .Where(e =>
                    (e.RaisedAtUtc < cutoffDate && e.IncidentId == null) ||
                    (e.Status == "completed" && e.CompletedAtUtc < cutoffDate) ||
                    (e.Status == "failed" && e.CreatedAt < cutoffDate))
                .ToListAsync(ct);

            var decommissionedVaultEvents = await _dbContext.KRPTEvents
                .Where(e => !e.IsArchived && e.VaultId != null)
                .Where(e => !_dbContext.Vaults.Any(v => v.Id == e.VaultId))
                .ToListAsync(ct);

            var orphanedOperatorEvents = await _dbContext.KRPTEvents
                .Where(e => !e.IsArchived && e.SentinelOperatorId != null)
                .Where(e => !_dbContext.SentinelOperators.Any(s => s.OperatorId == e.SentinelOperatorId && s.IsActive))
                .ToListAsync(ct);

            var allStaleEvents = staleEvents
                .Union(decommissionedVaultEvents)
                .Union(orphanedOperatorEvents)
                .DistinctBy(e => e.Id)
                .ToList();

            return allStaleEvents;
        }

        public async Task<List<KRPTQueueEntity>> GetStaleQueueItems(int staleDays, CancellationToken ct = default)
        {
            var cutoffDate = DateTime.UtcNow.AddDays(-staleDays);

            var staleQueueItems = await _dbContext.KRPTQueue
                .Where(q => !q.IsArchived)
                .Where(q =>
                    (q.ScheduledAt < cutoffDate && q.Status != "pending") ||
                    (q.Status == "completed" && q.CompletedAt < cutoffDate) ||
                    (q.Status == "failed" && q.RetryCount >= q.MaxRetries && q.CreatedAt < cutoffDate))
                .ToListAsync(ct);

            var decommissionedVaultQueueItems = await _dbContext.KRPTQueue
                .Where(q => !q.IsArchived && q.VaultId != null)
                .Where(q => !_dbContext.Vaults.Any(v => v.Id == q.VaultId))
                .ToListAsync(ct);

            var orphanedOperatorQueueItems = await _dbContext.KRPTQueue
                .Where(q => !q.IsArchived && q.SentinelOperatorId != null)
                .Where(q => !_dbContext.SentinelOperators.Any(s => s.OperatorId == q.SentinelOperatorId && s.IsActive))
                .ToListAsync(ct);

            var allStaleQueueItems = staleQueueItems
                .Union(decommissionedVaultQueueItems)
                .Union(orphanedOperatorQueueItems)
                .DistinctBy(q => q.Id)
                .ToList();

            return allStaleQueueItems;
        }

        private async Task<int> ArchiveTriggersAsync(
            List<KRPTTriggerEntity> triggers,
            string cleanupJobId,
            string archivedBy,
            string archivedByRole,
            CancellationToken ct)
        {
            var archivedCount = 0;

            foreach (var trigger in triggers)
            {
                var archive = new KRPTArchiveEntity
                {
                    Id = Guid.Empty,
                    ArchiveId = $"ARCH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..12].ToUpper()}",
                    OriginalId = trigger.Id,
                    OriginalRecordId = trigger.TriggerId,
                    RecordType = "TRIGGER",
                    OriginalDataJson = JsonSerializer.Serialize(trigger),
                    TriggerId = trigger.TriggerId,
                    VaultId = trigger.VaultId,
                    EnvironmentId = trigger.EnvironmentId,
                    IncidentId = trigger.IncidentId,
                    SentinelOperatorId = trigger.SentinelOperatorId,
                    ArchiveReason = DetermineStaleReason(trigger),
                    ArchiveCategory = DetermineArchiveCategory(trigger),
                    StaleDays = (int)(DateTime.UtcNow - trigger.CreatedAt).TotalDays,
                    OriginalCreatedAt = trigger.CreatedAt,
                    OriginalUpdatedAt = trigger.UpdatedAt,
                    ArchivedAt = DateTime.UtcNow,
                    ArchivedBy = archivedBy,
                    ArchivedByRole = archivedByRole,
                    CleanupJobId = cleanupJobId,
                    IsDryRun = false
                };

                _dbContext.KRPTArchive.Add(archive);

                trigger.IsArchived = true;
                trigger.ArchivedAt = DateTime.UtcNow;
                trigger.ArchivedBy = archivedBy;
                trigger.ArchiveReason = archive.ArchiveReason;
                trigger.IsActive = false;

                archivedCount++;
            }

            await _dbContext.SaveChangesAsync(ct);
            return archivedCount;
        }

        private async Task<int> ArchiveEventsAsync(
            List<KRPTEventEntity> events,
            string cleanupJobId,
            string archivedBy,
            string archivedByRole,
            CancellationToken ct)
        {
            var archivedCount = 0;

            foreach (var evt in events)
            {
                var archive = new KRPTArchiveEntity
                {
                    Id = Guid.Empty,
                    ArchiveId = $"ARCH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..12].ToUpper()}",
                    OriginalId = evt.Id,
                    OriginalRecordId = evt.EventId,
                    RecordType = "EVENT",
                    OriginalDataJson = JsonSerializer.Serialize(evt),
                    TriggerId = evt.TriggerId,
                    EventId = evt.EventId,
                    VaultId = evt.VaultId,
                    EnvironmentId = evt.EnvironmentId,
                    IncidentId = evt.IncidentId,
                    SentinelOperatorId = evt.SentinelOperatorId,
                    ArchiveReason = DetermineStaleReason(evt),
                    ArchiveCategory = DetermineArchiveCategory(evt),
                    StaleDays = (int)(DateTime.UtcNow - evt.CreatedAt).TotalDays,
                    OriginalCreatedAt = evt.CreatedAt,
                    ArchivedAt = DateTime.UtcNow,
                    ArchivedBy = archivedBy,
                    ArchivedByRole = archivedByRole,
                    CleanupJobId = cleanupJobId,
                    IsDryRun = false
                };

                _dbContext.KRPTArchive.Add(archive);

                evt.IsArchived = true;
                evt.ArchivedAt = DateTime.UtcNow;
                evt.ArchivedBy = archivedBy;
                evt.ArchiveReason = archive.ArchiveReason;

                archivedCount++;
            }

            await _dbContext.SaveChangesAsync(ct);
            return archivedCount;
        }

        private async Task<int> ArchiveQueueItemsAsync(
            List<KRPTQueueEntity> queueItems,
            string cleanupJobId,
            string archivedBy,
            string archivedByRole,
            CancellationToken ct)
        {
            var archivedCount = 0;

            foreach (var item in queueItems)
            {
                var archive = new KRPTArchiveEntity
                {
                    Id = Guid.Empty,
                    ArchiveId = $"ARCH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..12].ToUpper()}",
                    OriginalId = item.Id,
                    OriginalRecordId = item.QueueItemId,
                    RecordType = "QUEUE_ITEM",
                    OriginalDataJson = JsonSerializer.Serialize(item),
                    TriggerId = item.TriggerId,
                    EventId = item.EventId,
                    QueueItemId = item.QueueItemId,
                    VaultId = item.VaultId,
                    EnvironmentId = item.EnvironmentId,
                    IncidentId = item.IncidentId,
                    SentinelOperatorId = item.SentinelOperatorId,
                    ArchiveReason = DetermineStaleReason(item),
                    ArchiveCategory = DetermineArchiveCategory(item),
                    StaleDays = (int)(DateTime.UtcNow - item.CreatedAt).TotalDays,
                    OriginalCreatedAt = item.CreatedAt,
                    OriginalUpdatedAt = item.UpdatedAt,
                    ArchivedAt = DateTime.UtcNow,
                    ArchivedBy = archivedBy,
                    ArchivedByRole = archivedByRole,
                    CleanupJobId = cleanupJobId,
                    IsDryRun = false
                };

                _dbContext.KRPTArchive.Add(archive);

                item.IsArchived = true;
                item.ArchivedAt = DateTime.UtcNow;
                item.ArchivedBy = archivedBy;
                item.ArchiveReason = archive.ArchiveReason;

                archivedCount++;
            }

            await _dbContext.SaveChangesAsync(ct);
            return archivedCount;
        }

        private string DetermineStaleReason(KRPTTriggerEntity trigger)
        {
            if (trigger.IncidentId == null && trigger.LastFiredAt == null)
                return "No associated active incident and never fired";
            if (trigger.VaultId != null && !_dbContext.Vaults.Any(v => v.Id == trigger.VaultId))
                return "Linked to decommissioned vault";
            if (trigger.SentinelOperatorId != null && !_dbContext.SentinelOperators.Any(s => s.OperatorId == trigger.SentinelOperatorId && s.IsActive))
                return "Associated to non-existent or inactive Sentinel operator";
            return "Older than threshold with no active incident";
        }

        private string DetermineStaleReason(KRPTEventEntity evt)
        {
            if (evt.Status == "completed")
                return "Completed event older than threshold";
            if (evt.Status == "failed")
                return "Failed event older than threshold";
            if (evt.VaultId != null && !_dbContext.Vaults.Any(v => v.Id == evt.VaultId))
                return "Linked to decommissioned vault";
            if (evt.SentinelOperatorId != null && !_dbContext.SentinelOperators.Any(s => s.OperatorId == evt.SentinelOperatorId && s.IsActive))
                return "Associated to non-existent or inactive Sentinel operator";
            return "Older than threshold with no active incident";
        }

        private string DetermineStaleReason(KRPTQueueEntity item)
        {
            if (item.Status == "completed")
                return "Completed queue item older than threshold";
            if (item.Status == "failed" && item.RetryCount >= item.MaxRetries)
                return "Failed queue item with max retries exceeded";
            if (item.VaultId != null && !_dbContext.Vaults.Any(v => v.Id == item.VaultId))
                return "Linked to decommissioned vault";
            if (item.SentinelOperatorId != null && !_dbContext.SentinelOperators.Any(s => s.OperatorId == item.SentinelOperatorId && s.IsActive))
                return "Associated to non-existent or inactive Sentinel operator";
            return "Older than threshold";
        }

        private string DetermineArchiveCategory(KRPTTriggerEntity trigger)
        {
            if (trigger.VaultId != null && !_dbContext.Vaults.Any(v => v.Id == trigger.VaultId))
                return "DECOMMISSIONED_VAULT";
            if (trigger.SentinelOperatorId != null && !_dbContext.SentinelOperators.Any(s => s.OperatorId == trigger.SentinelOperatorId && s.IsActive))
                return "ORPHANED_OPERATOR";
            return "STALE_AGE";
        }

        private string DetermineArchiveCategory(KRPTEventEntity evt)
        {
            if (evt.VaultId != null && !_dbContext.Vaults.Any(v => v.Id == evt.VaultId))
                return "DECOMMISSIONED_VAULT";
            if (evt.SentinelOperatorId != null && !_dbContext.SentinelOperators.Any(s => s.OperatorId == evt.SentinelOperatorId && s.IsActive))
                return "ORPHANED_OPERATOR";
            if (evt.Status == "completed")
                return "COMPLETED";
            if (evt.Status == "failed")
                return "FAILED";
            return "STALE_AGE";
        }

        private string DetermineArchiveCategory(KRPTQueueEntity item)
        {
            if (item.VaultId != null && !_dbContext.Vaults.Any(v => v.Id == item.VaultId))
                return "DECOMMISSIONED_VAULT";
            if (item.SentinelOperatorId != null && !_dbContext.SentinelOperators.Any(s => s.OperatorId == item.SentinelOperatorId && s.IsActive))
                return "ORPHANED_OPERATOR";
            if (item.Status == "completed")
                return "COMPLETED";
            if (item.Status == "failed")
                return "FAILED";
            return "STALE_AGE";
        }
    }

    public class KRPTCleanupRequest
    {
        public int StaleDays { get; set; } = 90;
        public bool DryRun { get; set; } = true;
        public string RequestedBy { get; set; } = string.Empty;
        public string RequestedByRole { get; set; } = string.Empty;
        public bool IncludeDecommissionedVaults { get; set; } = true;
        public bool IncludeOrphanedOperators { get; set; } = true;
    }

    public class KRPTCleanupResult
    {
        public string CleanupJobId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public bool IsDryRun { get; set; }
        public string? Message { get; set; }
        public string? ErrorMessage { get; set; }
        public int TriggersIdentified { get; set; }
        public int EventsIdentified { get; set; }
        public int QueueItemsIdentified { get; set; }
        public int TriggersArchived { get; set; }
        public int EventsArchived { get; set; }
        public int QueueItemsArchived { get; set; }
        public string? ExportPath { get; set; }
        public int ExportedRecordCount { get; set; }
        public string RequestedBy { get; set; } = string.Empty;
        public string RequestedByRole { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration => CompletedAt - StartedAt;
    }

    public class KRPTCleanupPreviewResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime PreviewTime { get; set; }
        public int StaleDays { get; set; }
        public int TotalTriggersToArchive { get; set; }
        public int TotalEventsToArchive { get; set; }
        public int TotalQueueItemsToArchive { get; set; }
        public List<KRPTTriggerPreview> StaleTriggers { get; set; } = new();
        public List<KRPTEventPreview> StaleEvents { get; set; } = new();
        public List<KRPTQueueItemPreview> StaleQueueItems { get; set; } = new();
    }

    public class KRPTTriggerPreview
    {
        public string TriggerId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string TriggerType { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public string? EnvironmentId { get; set; }
        public string? IncidentId { get; set; }
        public string? SentinelOperatorId { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? LastFiredAt { get; set; }
        public string StaleReason { get; set; } = string.Empty;
    }

    public class KRPTEventPreview
    {
        public string EventId { get; set; } = string.Empty;
        public string TriggerId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public string? IncidentId { get; set; }
        public string? SentinelOperatorId { get; set; }
        public DateTime RaisedAtUtc { get; set; }
        public string Status { get; set; } = string.Empty;
        public string StaleReason { get; set; } = string.Empty;
    }

    public class KRPTQueueItemPreview
    {
        public string QueueItemId { get; set; } = string.Empty;
        public string TriggerId { get; set; } = string.Empty;
        public string ActionType { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public string? SentinelOperatorId { get; set; }
        public DateTime ScheduledAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public string StaleReason { get; set; } = string.Empty;
    }

    public class KRPTCleanupExportResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string CleanupJobId { get; set; } = string.Empty;
        public DateTime ExportTime { get; set; }
        public string? ExportPath { get; set; }
        public string? ExportData { get; set; }
        public int TotalRecords { get; set; }
        public int TriggersExported { get; set; }
        public int EventsExported { get; set; }
        public int QueueItemsExported { get; set; }
    }

    public class KRPTExportData
    {
        public DateTime ExportTime { get; set; }
        public string CleanupJobId { get; set; } = string.Empty;
        public List<KRPTTriggerEntity> Triggers { get; set; } = new();
        public List<KRPTEventEntity> Events { get; set; } = new();
        public List<KRPTQueueEntity> QueueItems { get; set; } = new();
    }
}
