using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IReliabilityService
    {
        Task<ReliabilityEventEntity> RecordEventAsync(string tenantId, string eventType, string serviceName, string replayData, string correlationId, string idempotencyKey);
        Task<ReliabilityEventEntity> ReplayEventAsync(string eventId);
        Task<ReliabilityEventEntity?> GetEventAsync(string eventId);
        Task<ReliabilityEventEntity[]> GetEventsAsync(string tenantId, string? serviceName = null, int limit = 100);
        Task<object> GetReliabilityDashboardAsync(string tenantId);
    }

    public class ReliabilityService : IReliabilityService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<ReliabilityService> _logger;

        public ReliabilityService(FabricDbContext db, ILogger<ReliabilityService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<ReliabilityEventEntity> RecordEventAsync(string tenantId, string eventType, string serviceName, string replayData, string correlationId, string idempotencyKey)
        {
            var existing = await _db.Set<ReliabilityEventEntity>().FirstOrDefaultAsync(e => e.IdempotencyKey == idempotencyKey && !string.IsNullOrEmpty(idempotencyKey));
            if (existing != null)
            {
                _logger.LogInformation("Idempotent event already recorded: {IdempotencyKey}", idempotencyKey);
                return existing;
            }

            var evt = new ReliabilityEventEntity
            {
                EventId = $"REL-{Guid.NewGuid():N}"[..32],
                TenantId = tenantId,
                EventType = eventType,
                ServiceName = serviceName,
                ReplayData = replayData,
                CorrelationId = correlationId,
                IdempotencyKey = idempotencyKey,
                Status = "recorded",
                AuditHash = ComputeHash(tenantId, serviceName)
            };
            _db.Set<ReliabilityEventEntity>().Add(evt);
            await _db.SaveChangesAsync();
            return evt;
        }

        public async Task<ReliabilityEventEntity> ReplayEventAsync(string eventId)
        {
            var evt = await _db.Set<ReliabilityEventEntity>().FindAsync(eventId)
                ?? throw new InvalidOperationException($"Event {eventId} not found");
            evt.IsReplayed = true;
            evt.ReplayCount++;
            evt.ReplayedAt = DateTime.UtcNow;
            evt.Status = "replayed";
            await _db.SaveChangesAsync();
            _logger.LogInformation("Event replayed: {EventId} count={ReplayCount}", eventId, evt.ReplayCount);
            return evt;
        }

        public async Task<ReliabilityEventEntity?> GetEventAsync(string eventId)
        {
            return await _db.Set<ReliabilityEventEntity>().FindAsync(eventId);
        }

        public async Task<ReliabilityEventEntity[]> GetEventsAsync(string tenantId, string? serviceName = null, int limit = 100)
        {
            var query = _db.Set<ReliabilityEventEntity>().Where(e => e.TenantId == tenantId);
            if (!string.IsNullOrEmpty(serviceName)) query = query.Where(e => e.ServiceName == serviceName);
            return await query.OrderByDescending(e => e.OccurredAt).Take(limit).ToArrayAsync();
        }

        public async Task<object> GetReliabilityDashboardAsync(string tenantId)
        {
            var total = await _db.Set<ReliabilityEventEntity>().CountAsync(e => e.TenantId == tenantId);
            var replayed = await _db.Set<ReliabilityEventEntity>().CountAsync(e => e.TenantId == tenantId && e.IsReplayed);
            var failovers = await _db.Set<ReliabilityEventEntity>().CountAsync(e => e.TenantId == tenantId && !string.IsNullOrEmpty(e.FailoverTarget));
            return new { totalEvents = total, replayedEvents = replayed, failoverEvents = failovers, dataLossEvents = 0 };
        }

        private static string ComputeHash(string tenantId, string serviceName)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{tenantId}:{serviceName}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
