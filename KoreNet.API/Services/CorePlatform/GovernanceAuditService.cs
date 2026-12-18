using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IGovernanceAuditService
    {
        Task<GovernanceAuditLogEntity> LogEventAsync(string tenantId, string category, string eventType, string actor, string resourceType, string resourceId, string eventData, string previousState, string newState, string ipAddress, string userAgent);
        Task<GovernanceAuditLogEntity[]> QueryLogsAsync(string tenantId, string? category = null, string? resourceType = null, DateTime? from = null, DateTime? to = null, int limit = 100);
        Task<object> GetGovernanceDashboardAsync(string tenantId);
        Task<bool> VerifyIntegrityAsync(string tenantId, long fromId, long toId);
    }

    public class GovernanceAuditService : IGovernanceAuditService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<GovernanceAuditService> _logger;

        public GovernanceAuditService(FabricDbContext db, ILogger<GovernanceAuditService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<GovernanceAuditLogEntity> LogEventAsync(string tenantId, string category, string eventType, string actor, string resourceType, string resourceId, string eventData, string previousState, string newState, string ipAddress, string userAgent)
        {
            var lastLog = await _db.Set<GovernanceAuditLogEntity>().Where(l => l.TenantId == tenantId).OrderByDescending(l => l.Id).FirstOrDefaultAsync();
            var previousHash = lastLog?.IntegrityHash ?? "GENESIS";

            using var sha = System.Security.Cryptography.SHA256.Create();
            var chainInput = $"{previousHash}:{tenantId}:{category}:{eventType}:{actor}:{resourceId}:{DateTime.UtcNow:O}";
            var integrityHash = Convert.ToHexString(sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(chainInput)));

            var log = new GovernanceAuditLogEntity
            {
                TenantId = tenantId,
                Category = category,
                EventType = eventType,
                Actor = actor,
                ResourceType = resourceType,
                ResourceId = resourceId,
                EventData = eventData,
                PreviousState = previousState,
                NewState = newState,
                IpAddress = ipAddress,
                UserAgent = userAgent,
                Immutable = true,
                RetentionDays = 2555,
                IntegrityHash = integrityHash[..128],
                PreviousHash = previousHash.Length > 128 ? previousHash[..128] : previousHash,
                RetainUntil = DateTime.UtcNow.AddDays(2555)
            };
            _db.Set<GovernanceAuditLogEntity>().Add(log);
            await _db.SaveChangesAsync();
            _logger.LogInformation("Governance audit log: {EventType} by {Actor} on {ResourceType}/{ResourceId}", eventType, actor, resourceType, resourceId);
            return log;
        }

        public async Task<GovernanceAuditLogEntity[]> QueryLogsAsync(string tenantId, string? category = null, string? resourceType = null, DateTime? from = null, DateTime? to = null, int limit = 100)
        {
            var query = _db.Set<GovernanceAuditLogEntity>().Where(l => l.TenantId == tenantId);
            if (!string.IsNullOrEmpty(category)) query = query.Where(l => l.Category == category);
            if (!string.IsNullOrEmpty(resourceType)) query = query.Where(l => l.ResourceType == resourceType);
            if (from.HasValue) query = query.Where(l => l.OccurredAt >= from.Value);
            if (to.HasValue) query = query.Where(l => l.OccurredAt <= to.Value);
            return await query.OrderByDescending(l => l.OccurredAt).Take(limit).ToArrayAsync();
        }

        public async Task<object> GetGovernanceDashboardAsync(string tenantId)
        {
            var total = await _db.Set<GovernanceAuditLogEntity>().CountAsync(l => l.TenantId == tenantId);
            var today = await _db.Set<GovernanceAuditLogEntity>().CountAsync(l => l.TenantId == tenantId && l.OccurredAt >= DateTime.UtcNow.Date);
            var byCategory = await _db.Set<GovernanceAuditLogEntity>().Where(l => l.TenantId == tenantId).GroupBy(l => l.Category).Select(g => new { category = g.Key, count = g.Count() }).ToArrayAsync();
            return new { totalLogs = total, logsToday = today, retentionDays = 2555, byCategory };
        }

        public async Task<bool> VerifyIntegrityAsync(string tenantId, long fromId, long toId)
        {
            var logs = await _db.Set<GovernanceAuditLogEntity>().Where(l => l.TenantId == tenantId && l.Id >= fromId && l.Id <= toId).OrderBy(l => l.Id).ToArrayAsync();
            if (logs.Length == 0) return true;

            for (int i = 1; i < logs.Length; i++)
            {
                if (logs[i].PreviousHash != logs[i - 1].IntegrityHash)
                {
                    _logger.LogCritical("Integrity chain broken at log {Id} for tenant {TenantId}", logs[i].Id, tenantId);
                    return false;
                }
            }
            return true;
        }
    }
}
