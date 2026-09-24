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
    public interface IUniversalSettlementService
    {
        Task<SettlementConfigurationEntity> ConfigureSettlementAsync(string tenantId, string railId, string settlementWindows, string cutoffTimes, string currencyMappings, string counterpartyMappings, string routingLogic, string capabilityFlags);
        Task<SettlementConfigurationEntity?> GetConfigurationAsync(string configId);
        Task<SettlementConfigurationEntity[]> ListConfigurationsAsync(string tenantId);
        Task<SettlementConfigurationEntity> UpdateConfigurationAsync(string configId, string settlementWindows, string cutoffTimes, string currencyMappings, string counterpartyMappings, string routingLogic, string capabilityFlags);
    }

    public class UniversalSettlementService : IUniversalSettlementService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<UniversalSettlementService> _logger;

        public UniversalSettlementService(FabricDbContext db, ILogger<UniversalSettlementService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<SettlementConfigurationEntity> ConfigureSettlementAsync(string tenantId, string railId, string settlementWindows, string cutoffTimes, string currencyMappings, string counterpartyMappings, string routingLogic, string capabilityFlags)
        {
            var configId = $"SCFG-{Guid.NewGuid():N}"[..32];

            var config = new SettlementConfigurationEntity
            {
                ConfigId = configId,
                TenantId = tenantId,
                RailId = railId,
                SettlementWindows = settlementWindows,
                CutoffTimes = cutoffTimes,
                CurrencyMappings = currencyMappings,
                CounterpartyMappings = counterpartyMappings,
                RoutingLogic = routingLogic,
                CapabilityFlags = capabilityFlags,
                Version = 1,
                Status = "active",
                AuditHash = ComputeAuditHash(configId, tenantId, railId)
            };

            _db.Set<SettlementConfigurationEntity>().Add(config);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Settlement configured: {ConfigId} for tenant {TenantId} rail {RailId}", configId, tenantId, railId);
            return config;
        }

        public async Task<SettlementConfigurationEntity?> GetConfigurationAsync(string configId)
        {
            return await _db.Set<SettlementConfigurationEntity>().FindAsync(configId);
        }

        public async Task<SettlementConfigurationEntity[]> ListConfigurationsAsync(string tenantId)
        {
            return await _db.Set<SettlementConfigurationEntity>()
                .Where(c => c.TenantId == tenantId && c.Status == "active")
                .OrderByDescending(c => c.CreatedAt)
                .ToArrayAsync();
        }

        public async Task<SettlementConfigurationEntity> UpdateConfigurationAsync(string configId, string settlementWindows, string cutoffTimes, string currencyMappings, string counterpartyMappings, string routingLogic, string capabilityFlags)
        {
            var config = await _db.Set<SettlementConfigurationEntity>().FindAsync(configId)
                ?? throw new InvalidOperationException($"Settlement configuration {configId} not found");

            config.SettlementWindows = settlementWindows;
            config.CutoffTimes = cutoffTimes;
            config.CurrencyMappings = currencyMappings;
            config.CounterpartyMappings = counterpartyMappings;
            config.RoutingLogic = routingLogic;
            config.CapabilityFlags = capabilityFlags;
            config.Version++;
            config.UpdatedAt = DateTime.UtcNow;
            config.AuditHash = ComputeAuditHash(configId, config.TenantId, config.RailId);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Settlement config updated: {ConfigId} version={Version}", configId, config.Version);
            return config;
        }

        private static string ComputeAuditHash(string configId, string tenantId, string railId)
        {
            using var sha = SHA256.Create();
            var input = $"{configId}:{tenantId}:{railId}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
