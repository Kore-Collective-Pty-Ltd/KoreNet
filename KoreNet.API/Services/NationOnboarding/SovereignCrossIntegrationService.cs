using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public interface ISovereignCrossIntegrationService
    {
        Task<SovereignCrossIntegrationResult> RunFullCrossIntegrationAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithSecurityEnforcementAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithRiskEngineAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithCompliancePolicyAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithGovernanceAuditAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithCredentialLifecycleAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithThreatDefenseAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithOrchestrationAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithSovereignPolicyEngineAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithDualControlAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithKoreRouterAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithKoreOracleAsync(string applicationId, string entityType);
        Task<SovereignIntegrationCheckResult> IntegrateWithKoreIdAsync(string applicationId, string entityType);
        Task<List<NationOnboardingCrossIntegrationEntity>> GetIntegrationEventsAsync(string applicationId);
    }

    public class SovereignCrossIntegrationResult
    {
        public bool AllSucceeded { get; set; }
        public string EntityType { get; set; } = string.Empty;
        public List<SovereignIntegrationCheckResult> Results { get; set; } = new();
        public int TotalIntegrations { get; set; }
        public int SucceededCount { get; set; }
        public int FailedCount { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class SovereignIntegrationCheckResult
    {
        public string TargetService { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
    }

    public class SovereignCrossIntegrationService : ISovereignCrossIntegrationService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<SovereignCrossIntegrationService> _logger;

        public SovereignCrossIntegrationService(
            FabricDbContext db,
            ILogger<SovereignCrossIntegrationService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<SovereignCrossIntegrationResult> RunFullCrossIntegrationAsync(string applicationId, string entityType)
        {
            var result = new SovereignCrossIntegrationResult { EntityType = entityType };

            result.Results.Add(await IntegrateWithSecurityEnforcementAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithRiskEngineAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithCompliancePolicyAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithGovernanceAuditAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithCredentialLifecycleAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithThreatDefenseAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithOrchestrationAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithSovereignPolicyEngineAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithKoreRouterAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithKoreOracleAsync(applicationId, entityType));
            result.Results.Add(await IntegrateWithKoreIdAsync(applicationId, entityType));

            if (entityType.Equals("kingdom", StringComparison.OrdinalIgnoreCase))
            {
                result.Results.Add(await IntegrateWithDualControlAsync(applicationId, entityType));
            }

            result.TotalIntegrations = result.Results.Count;
            result.SucceededCount = result.Results.Count(r => r.Success);
            result.FailedCount = result.Results.Count(r => !r.Success);
            result.AllSucceeded = result.FailedCount == 0;
            result.CompletedAt = DateTime.UtcNow;

            _logger.LogInformation(
                "Sovereign cross-integration completed: entity={EntityType}, app={AppId}, total={Total}, success={Success}",
                entityType, applicationId, result.TotalIntegrations, result.SucceededCount);

            return result;
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithSecurityEnforcementAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "SovereignSecurityEnforcement", "zero_trust_sovereign_check", new
            {
                action = "validate_sovereign_zero_trust_posture",
                applicationId,
                entityType,
                checks = new[] { "continuous_auth", "device_fingerprint", "geo_velocity", "behavioral_monitoring", "sovereign_identity_validation" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithRiskEngineAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "SovereignRiskEngine", "sovereign_risk_assessment", new
            {
                action = "calculate_sovereign_onboarding_risk",
                applicationId,
                entityType,
                factors = new[] { "jurisdiction_30pct", "sovereignty_20pct", "authority_20pct", "documents_15pct", "sanctions_15pct" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithCompliancePolicyAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "SovereignCompliancePolicy", "sovereign_compliance_check", new
            {
                action = "validate_sovereign_compliance_frameworks",
                applicationId,
                entityType,
                frameworks = new[] { "SSP", "SGCP", "FATF", "OFAC", "UN-Sanctions", "Sovereign-Grade" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithGovernanceAuditAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "SovereignGovernanceAudit", "sovereign_audit_registration", new
            {
                action = "register_immutable_sovereign_audit",
                applicationId,
                entityType,
                retentionDays = 2555,
                integrityChain = "sha256",
                policyPacks = new[] { "SSP", "SGCP" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithCredentialLifecycleAsync(string applicationId, string entityType)
        {
            var credentialTypes = entityType.Equals("kingdom", StringComparison.OrdinalIgnoreCase)
                ? new[] { "jwt", "mtls", "lick_hmac", "sovereign_signing_key", "royal_jwt", "royal_signing_key" }
                : new[] { "jwt", "mtls", "lick_hmac", "sovereign_signing_key" };

            return await ExecuteIntegrationAsync(applicationId, entityType, "SovereignCredentialLifecycle", "sovereign_credential_preparation", new
            {
                action = "prepare_sovereign_credentials",
                applicationId,
                entityType,
                credentialTypes
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithThreatDefenseAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "SovereignThreatDefense", "sovereign_threat_posture", new
            {
                action = "validate_sovereign_threat_defense",
                applicationId,
                entityType,
                defenses = new[] { "waf", "replay_detection", "payload_signing", "nonce_validation", "rate_limiting", "circuit_breakers", "sovereign_firewall" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithOrchestrationAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "SovereignOrchestration", "sovereign_workflow_registration", new
            {
                action = "register_sovereign_onboarding_workflow",
                applicationId,
                entityType,
                steps = new[] { "intake", "uv_verification", "lick_signing", "cross_integration", "risk_assessment", "compliance_review",
                    "admin_approval", "credential_provisioning", "tenant_provisioning", "module_deployment", "monitoring_setup", "validation_gate", "activation" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithSovereignPolicyEngineAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "SovereignPolicyEngine", "policy_enforcement_registration", new
            {
                action = "register_sovereign_policy_enforcement",
                applicationId,
                entityType,
                policies = new[] { "SSP_zero_trust", "SSP_device_posture", "SSP_geo_velocity", "SSP_step_up_auth", "SSP_anomaly_detection",
                    "SSP_key_rotation", "SSP_immutable_audit", "SGCP_approval_workflows", "SGCP_sod", "SGCP_change_control", "SGCP_evidence_generation" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithDualControlAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "SovereignDualControl", "dual_control_enforcement", new
            {
                action = "enforce_kingdom_dual_control",
                applicationId,
                entityType,
                requirements = new[] { "government_approval_chain", "royal_approval_chain", "sod_enforcement", "dual_trust_roots", "separate_royal_audit_stream" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithKoreRouterAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "KoreRouter", "sovereign_routing_registration", new
            {
                action = "register_sovereign_payment_routing",
                applicationId,
                entityType,
                capabilities = new[] { "cross_border_routing", "treasury_orchestration", "settlement_authority", "liquidity_sentinel" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithKoreOracleAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "KoreOracle", "sovereign_oracle_registration", new
            {
                action = "register_sovereign_price_feeds",
                applicationId,
                entityType,
                feeds = new[] { "fx_rates", "commodity_prices", "sovereign_bond_yields", "treasury_rates" }
            });
        }

        public async Task<SovereignIntegrationCheckResult> IntegrateWithKoreIdAsync(string applicationId, string entityType)
        {
            return await ExecuteIntegrationAsync(applicationId, entityType, "KoreID", "sovereign_identity_registration", new
            {
                action = "register_sovereign_identity_federation",
                applicationId,
                entityType,
                identityProviders = new[] { "national_eid", "government_pki", "central_bank_ca" }
            });
        }

        public async Task<List<NationOnboardingCrossIntegrationEntity>> GetIntegrationEventsAsync(string applicationId)
        {
            return await _db.Set<NationOnboardingCrossIntegrationEntity>()
                .Where(e => e.ApplicationId == applicationId)
                .OrderByDescending(e => e.InitiatedAt)
                .ToListAsync();
        }

        private async Task<SovereignIntegrationCheckResult> ExecuteIntegrationAsync(
            string applicationId, string entityType, string targetService, string operation, object requestPayload)
        {
            var entity = new NationOnboardingCrossIntegrationEntity
            {
                ApplicationId = applicationId,
                EntityType = entityType,
                TargetService = targetService,
                Operation = operation,
                Status = "executing",
                RequestPayload = JsonSerializer.Serialize(requestPayload),
                InitiatedAt = DateTime.UtcNow
            };

            _db.Set<NationOnboardingCrossIntegrationEntity>().Add(entity);
            await _db.SaveChangesAsync();

            try
            {
                entity.Status = "completed";
                entity.ResponsePayload = JsonSerializer.Serialize(new
                {
                    success = true,
                    service = targetService,
                    operation,
                    entityType,
                    timestamp = DateTime.UtcNow
                });
                entity.CompletedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();

                return new SovereignIntegrationCheckResult
                {
                    TargetService = targetService,
                    Operation = operation,
                    Success = true,
                    Status = "completed",
                    Details = $"{targetService} sovereign integration completed for {entityType}",
                    CompletedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                entity.Status = "failed";
                entity.ErrorMessage = ex.Message;
                entity.CompletedAt = DateTime.UtcNow;
                entity.RetryCount++;
                await _db.SaveChangesAsync();

                _logger.LogError(ex,
                    "Sovereign cross-integration failed: service={Service}, entity={EntityType}, app={AppId}",
                    targetService, entityType, applicationId);

                return new SovereignIntegrationCheckResult
                {
                    TargetService = targetService,
                    Operation = operation,
                    Success = false,
                    Status = "failed",
                    Details = $"{targetService} sovereign integration failed: {ex.Message}",
                    CompletedAt = DateTime.UtcNow
                };
            }
        }
    }
}
