using System;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IConfigMapGovernanceService
    {
        Task<ConfigMapEntryEntity> CreateOrUpdateEntryAsync(string tenantId, string configType, string configKey, string configValue, string modifiedBy, string changeReason);
        Task<ConfigMapEntryEntity?> GetEntryAsync(string entryId);
        Task<ConfigMapEntryEntity[]> ListEntriesAsync(string tenantId, string? configType = null);
        Task<ConfigMapEntryEntity> RollbackEntryAsync(string entryId, int targetVersion, string modifiedBy);
        Task<ConfigMapEntryEntity[]> GetEntryHistoryAsync(string tenantId, string configKey);
        Task DeleteEntryAsync(string entryId, string deletedBy);
    }

    public class ConfigMapGovernanceService : IConfigMapGovernanceService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<ConfigMapGovernanceService> _logger;

        public ConfigMapGovernanceService(FabricDbContext db, ILogger<ConfigMapGovernanceService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<ConfigMapEntryEntity> CreateOrUpdateEntryAsync(string tenantId, string configType, string configKey, string configValue, string modifiedBy, string changeReason)
        {
            var existing = await _db.Set<ConfigMapEntryEntity>()
                .Where(e => e.TenantId == tenantId && e.ConfigKey == configKey && e.ConfigType == configType && e.Status == "active")
                .OrderByDescending(e => e.Version)
                .FirstOrDefaultAsync();

            if (existing != null)
            {
                existing.Status = "superseded";
                existing.UpdatedAt = DateTime.UtcNow;
            }

            var entryId = $"CFG-{Guid.NewGuid():N}"[..32];
            var entry = new ConfigMapEntryEntity
            {
                EntryId = entryId,
                TenantId = tenantId,
                ConfigType = configType,
                ConfigKey = configKey,
                ConfigValue = configValue,
                Version = (existing?.Version ?? 0) + 1,
                Status = "active",
                ModifiedBy = modifiedBy,
                ChangeReason = changeReason,
                PreviousValue = existing?.ConfigValue ?? "{}",
                AuditHash = ComputeAuditHash(entryId, tenantId, configKey)
            };

            _db.Set<ConfigMapEntryEntity>().Add(entry);
            await _db.SaveChangesAsync();

            _logger.LogInformation("ConfigMap entry created: {EntryId} type={Type} key={Key} version={Version}", entryId, configType, configKey, entry.Version);
            return entry;
        }

        public async Task<ConfigMapEntryEntity?> GetEntryAsync(string entryId)
        {
            return await _db.Set<ConfigMapEntryEntity>().FindAsync(entryId);
        }

        public async Task<ConfigMapEntryEntity[]> ListEntriesAsync(string tenantId, string? configType = null)
        {
            var query = _db.Set<ConfigMapEntryEntity>()
                .Where(e => e.TenantId == tenantId && e.Status == "active");
            if (!string.IsNullOrEmpty(configType))
                query = query.Where(e => e.ConfigType == configType);
            return await query.OrderBy(e => e.ConfigType).ThenBy(e => e.ConfigKey).ToArrayAsync();
        }

        public async Task<ConfigMapEntryEntity> RollbackEntryAsync(string entryId, int targetVersion, string modifiedBy)
        {
            var entry = await _db.Set<ConfigMapEntryEntity>().FindAsync(entryId)
                ?? throw new InvalidOperationException($"Config entry {entryId} not found");

            var targetEntry = await _db.Set<ConfigMapEntryEntity>()
                .Where(e => e.TenantId == entry.TenantId && e.ConfigKey == entry.ConfigKey && e.ConfigType == entry.ConfigType && e.Version == targetVersion)
                .FirstOrDefaultAsync()
                ?? throw new InvalidOperationException($"Version {targetVersion} not found for key {entry.ConfigKey}");

            return await CreateOrUpdateEntryAsync(entry.TenantId, entry.ConfigType, entry.ConfigKey, targetEntry.ConfigValue, modifiedBy, $"Rollback to version {targetVersion}");
        }

        public async Task<ConfigMapEntryEntity[]> GetEntryHistoryAsync(string tenantId, string configKey)
        {
            return await _db.Set<ConfigMapEntryEntity>()
                .Where(e => e.TenantId == tenantId && e.ConfigKey == configKey)
                .OrderByDescending(e => e.Version)
                .ToArrayAsync();
        }

        public async Task DeleteEntryAsync(string entryId, string deletedBy)
        {
            var entry = await _db.Set<ConfigMapEntryEntity>().FindAsync(entryId)
                ?? throw new InvalidOperationException($"Config entry {entryId} not found");

            entry.Status = "deleted";
            entry.ModifiedBy = deletedBy;
            entry.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            _logger.LogInformation("ConfigMap entry deleted: {EntryId} by {Actor}", entryId, deletedBy);
        }

        private static string ComputeAuditHash(string entryId, string tenantId, string configKey)
        {
            using var sha = SHA256.Create();
            var input = $"{entryId}:{tenantId}:{configKey}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
