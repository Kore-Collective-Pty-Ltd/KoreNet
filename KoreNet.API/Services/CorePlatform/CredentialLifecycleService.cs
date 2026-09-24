using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface ICredentialLifecycleService
    {
        Task<CredentialLifecycleEntity> ScheduleRotationAsync(string credentialId, string tenantId, DateTime rotationAt, string initiatedBy);
        Task<CredentialLifecycleEntity> RevokeCredentialAsync(string credentialId, string tenantId, string reason, string initiatedBy);
        Task<CredentialLifecycleEntity> ExecuteRotationAsync(string entryId);
        Task<CredentialLifecycleEntity[]> GetLifecycleEntriesAsync(string tenantId, string? credentialId = null);
        Task<CredentialLifecycleEntity[]> GetPendingRotationsAsync();
        Task<object> GetLifecycleDashboardAsync(string tenantId);
    }

    public class CredentialLifecycleService : ICredentialLifecycleService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<CredentialLifecycleService> _logger;

        public CredentialLifecycleService(FabricDbContext db, ILogger<CredentialLifecycleService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<CredentialLifecycleEntity> ScheduleRotationAsync(string credentialId, string tenantId, DateTime rotationAt, string initiatedBy)
        {
            var entry = new CredentialLifecycleEntity
            {
                EntryId = $"CLF-{Guid.NewGuid():N}"[..32],
                CredentialId = credentialId,
                TenantId = tenantId,
                Action = "rotation",
                PreviousStatus = "active",
                NewStatus = "rotating",
                ScheduledAt = rotationAt,
                NextRotationAt = rotationAt.AddDays(90),
                InitiatedBy = initiatedBy,
                Status = "scheduled",
                AuditHash = ComputeHash(credentialId, tenantId)
            };
            _db.Set<CredentialLifecycleEntity>().Add(entry);
            await _db.SaveChangesAsync();
            _logger.LogInformation("Credential rotation scheduled: {CredentialId} at {RotationAt}", credentialId, rotationAt);
            return entry;
        }

        public async Task<CredentialLifecycleEntity> RevokeCredentialAsync(string credentialId, string tenantId, string reason, string initiatedBy)
        {
            var entry = new CredentialLifecycleEntity
            {
                EntryId = $"CLF-{Guid.NewGuid():N}"[..32],
                CredentialId = credentialId,
                TenantId = tenantId,
                Action = "revocation",
                Reason = reason,
                PreviousStatus = "active",
                NewStatus = "revoked",
                ExecutedAt = DateTime.UtcNow,
                InitiatedBy = initiatedBy,
                Status = "executed",
                AuditHash = ComputeHash(credentialId, tenantId)
            };
            _db.Set<CredentialLifecycleEntity>().Add(entry);

            var cred = await _db.Set<TenantCredentialEntity>().FindAsync(credentialId);
            if (cred != null)
            {
                cred.Status = "revoked";
                cred.RevokedAt = DateTime.UtcNow;
            }

            await _db.SaveChangesAsync();
            _logger.LogWarning("Credential revoked: {CredentialId} reason: {Reason}", credentialId, reason);
            return entry;
        }

        public async Task<CredentialLifecycleEntity> ExecuteRotationAsync(string entryId)
        {
            var entry = await _db.Set<CredentialLifecycleEntity>().FindAsync(entryId)
                ?? throw new InvalidOperationException($"Lifecycle entry {entryId} not found");
            entry.Status = "executed";
            entry.ExecutedAt = DateTime.UtcNow;
            entry.NewStatus = "rotated";
            await _db.SaveChangesAsync();
            _logger.LogInformation("Credential rotation executed: {EntryId}", entryId);
            return entry;
        }

        public async Task<CredentialLifecycleEntity[]> GetLifecycleEntriesAsync(string tenantId, string? credentialId = null)
        {
            var query = _db.Set<CredentialLifecycleEntity>().Where(e => e.TenantId == tenantId);
            if (!string.IsNullOrEmpty(credentialId)) query = query.Where(e => e.CredentialId == credentialId);
            return await query.OrderByDescending(e => e.CreatedAt).ToArrayAsync();
        }

        public async Task<CredentialLifecycleEntity[]> GetPendingRotationsAsync()
        {
            return await _db.Set<CredentialLifecycleEntity>()
                .Where(e => e.Status == "scheduled" && e.ScheduledAt <= DateTime.UtcNow)
                .OrderBy(e => e.ScheduledAt)
                .ToArrayAsync();
        }

        public async Task<object> GetLifecycleDashboardAsync(string tenantId)
        {
            var total = await _db.Set<CredentialLifecycleEntity>().CountAsync(e => e.TenantId == tenantId);
            var pending = await _db.Set<CredentialLifecycleEntity>().CountAsync(e => e.TenantId == tenantId && e.Status == "scheduled");
            var revoked = await _db.Set<CredentialLifecycleEntity>().CountAsync(e => e.TenantId == tenantId && e.Action == "revocation");
            var recent = await _db.Set<CredentialLifecycleEntity>().Where(e => e.TenantId == tenantId).OrderByDescending(e => e.CreatedAt).Take(10).ToArrayAsync();
            return new { totalEntries = total, pendingRotations = pending, totalRevocations = revoked, recentEntries = recent.Select(e => new { e.EntryId, e.CredentialId, e.Action, e.Status, e.CreatedAt }).ToArray() };
        }

        private static string ComputeHash(string credentialId, string tenantId)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{credentialId}:{tenantId}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
