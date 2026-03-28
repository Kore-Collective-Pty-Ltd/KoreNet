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
    public interface IModuleRegistryService
    {
        Task<ModuleRegistrationEntity> RegisterModuleAsync(string tenantId, string moduleName, string moduleType, string endpoint, string configuration);
        Task<ModuleRegistrationEntity?> GetModuleAsync(string moduleId);
        Task<ModuleRegistrationEntity[]> ListModulesAsync(string tenantId, string? moduleType = null);
        Task<ModuleRegistrationEntity> UpdateHeartbeatAsync(string moduleId, string metrics, string healthStatus);
        Task<ModuleRegistrationEntity> DeregisterModuleAsync(string moduleId);
        Task<ModuleRegistrationEntity> ActivateModuleAsync(string moduleId);
    }

    public class ModuleRegistryService : IModuleRegistryService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<ModuleRegistryService> _logger;

        private static readonly string[] ValidModuleTypes = new[]
        {
            "liquidity_sentinel", "treasury_orchestration", "fraud_monitoring",
            "reconciliation_engine", "risk_monitoring"
        };

        public ModuleRegistryService(FabricDbContext db, ILogger<ModuleRegistryService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<ModuleRegistrationEntity> RegisterModuleAsync(string tenantId, string moduleName, string moduleType, string endpoint, string configuration)
        {
            var moduleId = $"MOD-{Guid.NewGuid():N}"[..32];

            var defaultMetrics = JsonSerializer.Serialize(new
            {
                requestsTotal = 0,
                errorsTotal = 0,
                latencyP50Ms = 0,
                latencyP99Ms = 0,
                lastActivityAt = DateTime.UtcNow
            });

            var defaultHealth = JsonSerializer.Serialize(new
            {
                status = "healthy",
                uptime = "0s",
                memoryUsageMb = 0,
                cpuUsagePercent = 0,
                activeConnections = 0,
                checkedAt = DateTime.UtcNow
            });

            var module = new ModuleRegistrationEntity
            {
                ModuleId = moduleId,
                TenantId = tenantId,
                ModuleName = moduleName,
                ModuleType = moduleType,
                Version = "77777.7.7",
                Status = "registered",
                Configuration = configuration,
                Metrics = defaultMetrics,
                HealthStatus = defaultHealth,
                Endpoint = endpoint,
                RegisteredAt = DateTime.UtcNow,
                LastHeartbeatAt = DateTime.UtcNow,
                AuditHash = ComputeAuditHash(moduleId, tenantId, moduleName)
            };

            _db.Set<ModuleRegistrationEntity>().Add(module);
            await _db.SaveChangesAsync();

            module.Status = "active";
            module.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            _logger.LogInformation("Module registered: {ModuleId} name={Name} type={Type} for tenant {TenantId}", moduleId, moduleName, moduleType, tenantId);
            return module;
        }

        public async Task<ModuleRegistrationEntity?> GetModuleAsync(string moduleId)
        {
            return await _db.Set<ModuleRegistrationEntity>().FindAsync(moduleId);
        }

        public async Task<ModuleRegistrationEntity[]> ListModulesAsync(string tenantId, string? moduleType = null)
        {
            var query = _db.Set<ModuleRegistrationEntity>().Where(m => m.TenantId == tenantId);
            if (!string.IsNullOrEmpty(moduleType))
                query = query.Where(m => m.ModuleType == moduleType);
            return await query.OrderBy(m => m.ModuleName).ToArrayAsync();
        }

        public async Task<ModuleRegistrationEntity> UpdateHeartbeatAsync(string moduleId, string metrics, string healthStatus)
        {
            var module = await _db.Set<ModuleRegistrationEntity>().FindAsync(moduleId)
                ?? throw new InvalidOperationException($"Module {moduleId} not found");

            module.Metrics = metrics;
            module.HealthStatus = healthStatus;
            module.LastHeartbeatAt = DateTime.UtcNow;
            module.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            return module;
        }

        public async Task<ModuleRegistrationEntity> DeregisterModuleAsync(string moduleId)
        {
            var module = await _db.Set<ModuleRegistrationEntity>().FindAsync(moduleId)
                ?? throw new InvalidOperationException($"Module {moduleId} not found");

            module.Status = "deregistered";
            module.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            _logger.LogInformation("Module deregistered: {ModuleId}", moduleId);
            return module;
        }

        public async Task<ModuleRegistrationEntity> ActivateModuleAsync(string moduleId)
        {
            var module = await _db.Set<ModuleRegistrationEntity>().FindAsync(moduleId)
                ?? throw new InvalidOperationException($"Module {moduleId} not found");

            module.Status = "active";
            module.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();
            return module;
        }

        private static string ComputeAuditHash(string moduleId, string tenantId, string moduleName)
        {
            using var sha = SHA256.Create();
            var input = $"{moduleId}:{tenantId}:{moduleName}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
