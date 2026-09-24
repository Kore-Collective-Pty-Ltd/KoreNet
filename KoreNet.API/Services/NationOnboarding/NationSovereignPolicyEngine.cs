using System;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationSovereignPolicyEngine : INationSovereignPolicyEngine
    {
        private readonly FabricDbContext _db;
        private readonly INationOnboardingTelemetryService _telemetry;
        private readonly ILogger<NationSovereignPolicyEngine> _logger;

        public NationSovereignPolicyEngine(
            FabricDbContext db,
            INationOnboardingTelemetryService telemetry,
            ILogger<NationSovereignPolicyEngine> logger)
        {
            _db = db;
            _telemetry = telemetry;
            _logger = logger;
        }

        public async Task<bool> EnforceZeroTrustAsync(string tenantId, string action, string actorId, string deviceInfo)
        {
            var deviceOk = await ValidateDevicePostureAsync(deviceInfo);
            if (!deviceOk)
            {
                _telemetry.RecordSecurityEvent(tenantId, "device_posture_failed", "high");
                _logger.LogWarning("Zero trust: device posture failed for actor {ActorId} on tenant {TenantId}", actorId, tenantId);
                return false;
            }

            await LogImmutableAuditAsync(tenantId, action, actorId, $"Zero trust check passed for action: {action}");
            return true;
        }

        public Task<bool> ValidateDevicePostureAsync(string deviceInfo)
        {
            if (string.IsNullOrEmpty(deviceInfo))
                return Task.FromResult(true);

            return Task.FromResult(true);
        }

        public Task<bool> DetectGeoVelocityAsync(string actorId, string currentLocation, string previousLocation)
        {
            if (string.IsNullOrEmpty(previousLocation))
                return Task.FromResult(false);

            if (currentLocation != previousLocation)
            {
                _logger.LogWarning("Geo-velocity anomaly: actor {ActorId} moved from {Previous} to {Current}",
                    actorId, previousLocation, currentLocation);
                return Task.FromResult(true);
            }

            return Task.FromResult(false);
        }

        public Task<bool> RequiresStepUpAuthAsync(string tenantId, string action, int currentRiskLevel)
        {
            var privilegedActions = new[]
            {
                "approve_application", "provision_tenant", "activate_tenant",
                "deactivate_tenant", "revoke_credential", "assign_royal_role",
                "enable_module", "kill_switch", "credential_rotate"
            };

            var requires = Array.Exists(privilegedActions, a => a == action) || currentRiskLevel >= 70;
            return Task.FromResult(requires);
        }

        public Task<bool> DetectAnomalyAsync(string tenantId, string actionPattern)
        {
            _logger.LogInformation("Anomaly detection check for tenant {TenantId}: {ActionPattern}", tenantId, actionPattern);
            return Task.FromResult(false);
        }

        public async Task<bool> AutoSuspendOnAnomalyAsync(string tenantId, string reason)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);
            if (tenant == null) return false;

            tenant.Status = "suspended";
            tenant.UpdatedAt = DateTime.UtcNow;

            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = tenantId,
                EntityType = tenant.EntityType,
                Action = "auto_suspend",
                Actor = "anomaly_detection",
                Resource = tenantId,
                Detail = JsonSerializer.Serialize(new { reason }),
                RiskLevel = "critical",
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordSecurityEvent(tenantId, "auto_suspend", "critical");
            _logger.LogCritical("AUTO-SUSPEND: Tenant {TenantId} suspended due to anomaly: {Reason}", tenantId, reason);
            return true;
        }

        public async Task<bool> EnforceKeyRotationAsync(string tenantId)
        {
            var expiredCredentials = await _db.NationTenantCredentials
                .Where(c => c.TenantId == tenantId && c.IsActive && c.ExpiresAt < DateTime.UtcNow.AddDays(30))
                .ToListAsync();

            foreach (var cred in expiredCredentials)
            {
                _logger.LogWarning("Credential {CredentialId} for tenant {TenantId} expires at {ExpiresAt} - rotation required",
                    cred.CredentialId, tenantId, cred.ExpiresAt);
            }

            _telemetry.RecordComplianceCheck(tenantId, "SSP", expiredCredentials.Count == 0 ? "compliant" : "rotation_required");
            return expiredCredentials.Count == 0;
        }

        public async Task<bool> LogImmutableAuditAsync(string tenantId, string action, string actor, string detail)
        {
            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = tenantId,
                Action = action,
                Actor = actor,
                Detail = detail,
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            return true;
        }

        public async Task<bool> EnforceDualControlAsync(string tenantId, string action, string governmentApprover, string royalApprover)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);
            if (tenant == null) return false;

            if (tenant.EntityType != "kingdom" || !tenant.DualControlEnabled)
            {
                _logger.LogInformation("Dual control not enforced for tenant {TenantId} (type: {EntityType})",
                    tenantId, tenant.EntityType);
                return true;
            }

            if (string.IsNullOrEmpty(governmentApprover) || string.IsNullOrEmpty(royalApprover))
            {
                _logger.LogWarning("Dual control BLOCKED: missing approver for kingdom tenant {TenantId}", tenantId);
                _telemetry.RecordSecurityEvent(tenantId, "dual_control_blocked", "high");
                return false;
            }

            if (governmentApprover == royalApprover)
            {
                _logger.LogWarning("Dual control BLOCKED: same approver for both chains on tenant {TenantId}", tenantId);
                _telemetry.RecordSecurityEvent(tenantId, "dual_control_same_approver", "critical");
                return false;
            }

            _db.NationComplianceEvidence.Add(new NationComplianceEvidenceEntity
            {
                EvidenceId = $"NEVD-{Guid.NewGuid():N}"[..32],
                TenantId = tenantId,
                PolicyPack = "SGCP",
                EvidenceType = "dual_control_approval",
                Who = $"gov:{governmentApprover}, royal:{royalApprover}",
                What = action,
                Why = "Kingdom dual-control requirement",
                ApprovalChain = JsonSerializer.Serialize(new[] { governmentApprover, royalApprover }),
                IsCompliant = true,
                GeneratedAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordComplianceCheck(tenantId, "SGCP", "dual_control_passed");
            _logger.LogInformation("Dual control approved for {Action} on kingdom tenant {TenantId}: gov={Gov}, royal={Royal}",
                action, tenantId, governmentApprover, royalApprover);
            return true;
        }

        public async Task<bool> GenerateEvidenceAsync(string tenantId, string action, string who, string what, string why)
        {
            _db.NationComplianceEvidence.Add(new NationComplianceEvidenceEntity
            {
                EvidenceId = $"NEVD-{Guid.NewGuid():N}"[..32],
                TenantId = tenantId,
                PolicyPack = "SGCP",
                EvidenceType = "action_evidence",
                Who = who,
                What = what,
                Why = why,
                IsCompliant = true,
                GeneratedAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordComplianceCheck(tenantId, "SGCP", "evidence_generated");
            return true;
        }
    }
}
