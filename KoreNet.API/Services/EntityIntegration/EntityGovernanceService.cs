using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.EntityIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.EntityIntegration
{
    public interface IEntityGovernanceService
    {
        Task<EntityGovernancePolicyResult> CreatePolicyAsync(string entityId, string policyType, string policyName, Dictionary<string, object> policyRules, string enforcementLevel, string createdBy);
        Task<List<EntityGovernancePolicySummary>> GetPoliciesAsync(string entityId);
        Task<EntityConfigVersionResult> UpdateConfigAsync(string entityId, string configType, Dictionary<string, object> configData, string changedBy, string changeReason);
        Task<EntityConfigVersionResult> RollbackConfigAsync(string entityId, string configType, int targetVersion, string reason, string actor);
    }

    public class EntityGovernancePolicyResult
    {
        public bool Success { get; set; }
        public string PolicyId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class EntityGovernancePolicySummary
    {
        public string PolicyId { get; set; } = string.Empty;
        public string PolicyType { get; set; } = string.Empty;
        public string PolicyName { get; set; } = string.Empty;
        public string EnforcementLevel { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public int Version { get; set; }
    }

    public class EntityConfigVersionResult
    {
        public bool Success { get; set; }
        public int NewVersion { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class EntityGovernanceService : IEntityGovernanceService
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<EntityGovernanceService> _logger;

        public EntityGovernanceService(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<EntityGovernanceService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<EntityGovernancePolicyResult> CreatePolicyAsync(
            string entityId, string policyType, string policyName,
            Dictionary<string, object> policyRules, string enforcementLevel, string createdBy)
        {
            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null)
                return new EntityGovernancePolicyResult { Success = false, Message = "Entity not found" };

            var policyId = _koreIdService.GenerateEntityKoreId();

            var policy = new EntityGovernancePolicyEntity
            {
                PolicyId = policyId,
                EntityId = entityId,
                PolicyType = policyType,
                PolicyName = policyName,
                PolicyRules = JsonSerializer.Serialize(policyRules),
                EnforcementLevel = enforcementLevel,
                IsActive = true,
                Version = 1,
                CreatedBy = createdBy,
                AuditHash = ComputeHash($"policy:{policyId}:{entityId}:{DateTime.UtcNow:O}"),
                CreatedAt = DateTime.UtcNow
            };

            _db.EntityGovernancePolicies.Add(policy);

            _db.EntityAuditTrail.Add(new EntityAuditTrailEntity
            {
                EntityId = entityId,
                EventType = "governance_policy_created",
                Actor = createdBy,
                EventData = JsonSerializer.Serialize(new { policyId, policyType, policyName, enforcementLevel }),
                AuditHash = ComputeHash($"audit:policy:{policyId}:{DateTime.UtcNow:O}"),
                IsImmutable = true,
                OccurredAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("entity_governance_policy_created", new { policyId, entityId, policyType, policyName });

            return new EntityGovernancePolicyResult
            {
                Success = true,
                PolicyId = policyId,
                Message = $"Governance policy '{policyName}' created"
            };
        }

        public async Task<List<EntityGovernancePolicySummary>> GetPoliciesAsync(string entityId)
        {
            var policies = await _db.EntityGovernancePolicies
                .Where(p => p.EntityId == entityId)
                .OrderByDescending(p => p.CreatedAt)
                .ToListAsync();

            return policies.Select(p => new EntityGovernancePolicySummary
            {
                PolicyId = p.PolicyId,
                PolicyType = p.PolicyType,
                PolicyName = p.PolicyName,
                EnforcementLevel = p.EnforcementLevel,
                IsActive = p.IsActive,
                Version = p.Version
            }).ToList();
        }

        public async Task<EntityConfigVersionResult> UpdateConfigAsync(
            string entityId, string configType, Dictionary<string, object> configData,
            string changedBy, string changeReason)
        {
            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null)
                return new EntityConfigVersionResult { Success = false, Message = "Entity not found" };

            var latestVersion = await _db.EntityConfigVersions
                .Where(v => v.EntityId == entityId && v.ConfigType == configType)
                .OrderByDescending(v => v.Version)
                .FirstOrDefaultAsync();

            var newVersion = (latestVersion?.Version ?? 0) + 1;

            _db.EntityConfigVersions.Add(new EntityConfigVersionEntity
            {
                EntityId = entityId,
                Version = newVersion,
                ConfigType = configType,
                ConfigData = JsonSerializer.Serialize(configData),
                ChangedBy = changedBy,
                ChangeReason = changeReason,
                AuditHash = ComputeHash($"config:{entityId}:{configType}:v{newVersion}:{DateTime.UtcNow:O}"),
                CreatedAt = DateTime.UtcNow
            });

            switch (configType)
            {
                case "sla_rules":
                    entity.SlaRules = JsonSerializer.Serialize(configData);
                    break;
                case "routing_logic":
                    entity.RoutingLogic = JsonSerializer.Serialize(configData);
                    break;
                case "automation_triggers":
                    entity.AutomationTriggers = JsonSerializer.Serialize(configData);
                    break;
                case "monitoring_thresholds":
                    entity.MonitoringThresholds = JsonSerializer.Serialize(configData);
                    break;
            }

            entity.ConfigVersion = newVersion;
            entity.UpdatedAt = DateTime.UtcNow;

            _db.EntityAuditTrail.Add(new EntityAuditTrailEntity
            {
                EntityId = entityId,
                EventType = "config_updated",
                Actor = changedBy,
                EventData = JsonSerializer.Serialize(new { configType, newVersion, changeReason }),
                AuditHash = ComputeHash($"audit:config:{entityId}:{configType}:v{newVersion}:{DateTime.UtcNow:O}"),
                IsImmutable = true,
                OccurredAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("entity_config_updated", new { entityId, configType, newVersion, changedBy, changeReason });

            return new EntityConfigVersionResult
            {
                Success = true,
                NewVersion = newVersion,
                Message = $"Configuration '{configType}' updated to version {newVersion}"
            };
        }

        public async Task<EntityConfigVersionResult> RollbackConfigAsync(
            string entityId, string configType, int targetVersion, string reason, string actor)
        {
            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null)
                return new EntityConfigVersionResult { Success = false, Message = "Entity not found" };

            var targetConfig = await _db.EntityConfigVersions
                .FirstOrDefaultAsync(v => v.EntityId == entityId && v.ConfigType == configType && v.Version == targetVersion);
            if (targetConfig == null)
                return new EntityConfigVersionResult { Success = false, Message = $"Version {targetVersion} not found for {configType}" };

            var configData = JsonSerializer.Deserialize<Dictionary<string, object>>(targetConfig.ConfigData);
            if (configData == null)
                return new EntityConfigVersionResult { Success = false, Message = "Failed to deserialize target config" };

            return await UpdateConfigAsync(entityId, configType, configData, actor, $"Rollback to v{targetVersion}: {reason}");
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }
    }
}
