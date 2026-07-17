using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationModuleService : INationModuleService
    {
        private readonly FabricDbContext _db;
        private readonly INationOnboardingTelemetryService _telemetry;
        private readonly ILogger<NationModuleService> _logger;

        private static readonly Dictionary<string, string> AvailableModules = new()
        {
            ["national_liquidity_sentinel"] = "National liquidity sentinel - alerts and triggers for sovereign liquidity",
            ["treasury_orchestration"] = "Treasury orchestration - sovereign treasury management and operations",
            ["national_reporting_hub"] = "National reporting hub - centralized regulatory and operational reporting",
            ["identity_federation"] = "Identity federation - eID and national ID integration hooks",
            ["national_sanctions_engine"] = "National sanctions and risk engine - real-time screening hooks",
            ["cross_border_routing"] = "Cross-border routing connectors - international payment routing",
            ["reconciliation_ledger_sync"] = "Reconciliation and ledger sync - settlement and ledger surfaces"
        };

        public NationModuleService(
            FabricDbContext db,
            INationOnboardingTelemetryService telemetry,
            ILogger<NationModuleService> logger)
        {
            _db = db;
            _telemetry = telemetry;
            _logger = logger;
        }

        public async Task<bool> EnableModuleAsync(string tenantId, string moduleName)
        {
            if (!AvailableModules.ContainsKey(moduleName))
            {
                _logger.LogWarning("Unknown module: {ModuleName}", moduleName);
                return false;
            }

            var existing = await _db.NationTenantModules
                .FirstOrDefaultAsync(m => m.TenantId == tenantId && m.ModuleName == moduleName);

            if (existing != null)
            {
                existing.Status = "enabled";
                existing.KillSwitchActive = false;
                existing.EnabledAt = DateTime.UtcNow;
            }
            else
            {
                var moduleId = $"NMOD-{Guid.NewGuid():N}"[..32];
                _db.NationTenantModules.Add(new NationTenantModuleEntity
                {
                    ModuleId = moduleId,
                    TenantId = tenantId,
                    ModuleName = moduleName,
                    Status = "enabled",
                    MetricsEndpoint = $"/api/nation/modules/{moduleName}/metrics",
                    EnabledAt = DateTime.UtcNow
                });
            }

            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = tenantId,
                Action = "module_enabled",
                Actor = "system",
                Resource = moduleName,
                Detail = JsonSerializer.Serialize(new { moduleName, description = AvailableModules[moduleName] }),
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordProvisioningEvent(tenantId, $"module_enabled:{moduleName}");
            _logger.LogInformation("Enabled module {ModuleName} for tenant {TenantId}", moduleName, tenantId);
            return true;
        }

        public async Task<bool> DisableModuleAsync(string tenantId, string moduleName)
        {
            var module = await _db.NationTenantModules
                .FirstOrDefaultAsync(m => m.TenantId == tenantId && m.ModuleName == moduleName);

            if (module == null) return false;

            module.Status = "disabled";
            module.DisabledAt = DateTime.UtcNow;

            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = tenantId,
                Action = "module_disabled",
                Actor = "system",
                Resource = moduleName,
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordProvisioningEvent(tenantId, $"module_disabled:{moduleName}");
            _logger.LogInformation("Disabled module {ModuleName} for tenant {TenantId}", moduleName, tenantId);
            return true;
        }

        public async Task<bool> ActivateKillSwitchAsync(string tenantId, string moduleName)
        {
            var module = await _db.NationTenantModules
                .FirstOrDefaultAsync(m => m.TenantId == tenantId && m.ModuleName == moduleName);

            if (module == null) return false;

            module.KillSwitchActive = true;
            module.Status = "killed";
            module.DisabledAt = DateTime.UtcNow;

            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = tenantId,
                Action = "module_kill_switch",
                Actor = "system",
                Resource = moduleName,
                Detail = JsonSerializer.Serialize(new { emergency = true }),
                RiskLevel = "high",
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordSecurityEvent(tenantId, $"kill_switch:{moduleName}", "high");
            _logger.LogWarning("KILL SWITCH activated for module {ModuleName} on tenant {TenantId}", moduleName, tenantId);
            return true;
        }

        public async Task<bool> RollbackModuleAsync(string tenantId, string moduleName)
        {
            var module = await _db.NationTenantModules
                .FirstOrDefaultAsync(m => m.TenantId == tenantId && m.ModuleName == moduleName);

            if (module == null) return false;

            module.Status = "rolled_back";
            module.KillSwitchActive = false;

            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = tenantId,
                Action = "module_rollback",
                Actor = "system",
                Resource = moduleName,
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordProvisioningEvent(tenantId, $"module_rollback:{moduleName}");
            _logger.LogInformation("Rolled back module {ModuleName} for tenant {TenantId}", moduleName, tenantId);
            return true;
        }

        public Task<List<string>> GetAvailableModulesAsync()
        {
            return Task.FromResult(new List<string>(AvailableModules.Keys));
        }
    }
}
