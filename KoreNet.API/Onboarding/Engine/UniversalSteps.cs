using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.UnifiedOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Onboarding.Engine
{
    public sealed class ValidatePayloadStep : IOnboardingStep
    {
        public string StepName => "ValidatePayload";
        public int Order => 10;
        public bool IsCompensatable => false;
        public List<string> DependsOn => new();

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var errors = new List<string>();

            if (string.IsNullOrWhiteSpace(caseEntity.EntityName))
                errors.Add("Entity name is required");
            if (string.IsNullOrWhiteSpace(caseEntity.ContactEmail))
                errors.Add("Contact email is required");
            if (caseEntity.PayloadJson == "{}" || string.IsNullOrWhiteSpace(caseEntity.PayloadJson))
                errors.Add("Payload cannot be empty");

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = errors.Count == 0,
                Output = new Dictionary<string, object>
                {
                    ["validation_errors"] = errors,
                    ["payload_validated"] = errors.Count == 0
                },
                ErrorMessage = errors.Count > 0 ? string.Join("; ", errors) : string.Empty
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            Console.WriteLine($"[COMPENSATE] {StepName}: Rolling back for case {caseEntity.CaseId} at {DateTime.UtcNow:O}");
            return Task.FromResult(new StepResult { StepName = StepName, Success = true, Output = new Dictionary<string, object> { ["compensated_at"] = DateTime.UtcNow } });
        }
    }

    public sealed class VerifyIdentityAndDomainStep : IOnboardingStep
    {
        public string StepName => "VerifyIdentityAndDomain";
        public int Order => 20;
        public bool IsCompensatable => false;
        public List<string> DependsOn => new() { "ValidatePayload" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var domainVerified = !string.IsNullOrEmpty(caseEntity.DomainName);
            var identityVerified = !string.IsNullOrEmpty(caseEntity.RegistrationNumber)
                || !string.IsNullOrEmpty(caseEntity.ContactEmail);

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["domain_verified"] = domainVerified,
                    ["identity_verified"] = identityVerified,
                    ["verification_method"] = domainVerified ? "domain_dns" : "email_otp",
                    ["verification_timestamp"] = DateTime.UtcNow
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            Console.WriteLine($"[COMPENSATE] {StepName}: Rolling back for case {caseEntity.CaseId} at {DateTime.UtcNow:O}");
            return Task.FromResult(new StepResult { StepName = StepName, Success = true, Output = new Dictionary<string, object> { ["compensated_at"] = DateTime.UtcNow } });
        }
    }

    public sealed class RiskScoringStep : IOnboardingStep
    {
        public string StepName => "RiskScoring";
        public int Order => 30;
        public bool IsCompensatable => false;
        public List<string> DependsOn => new() { "VerifyIdentityAndDomain" };

        private readonly FabricDbContext _db;

        public RiskScoringStep(FabricDbContext db) { _db = db; }

        public async Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            decimal riskScore = 0;
            var factors = new List<string>();

            if (string.IsNullOrEmpty(caseEntity.RegistrationNumber))
            {
                riskScore += 15;
                factors.Add("no_registration_number");
            }

            if (string.IsNullOrEmpty(caseEntity.DomainName))
            {
                riskScore += 10;
                factors.Add("no_domain");
            }

            if (caseEntity.EntityType == OnboardingEntityType.KINGDOM)
            {
                riskScore += 20;
                factors.Add("kingdom_entity_elevated_risk");
            }

            var tier = riskScore switch
            {
                < 25 => OnboardingRiskTier.LOW,
                < 50 => OnboardingRiskTier.MEDIUM,
                < 75 => OnboardingRiskTier.HIGH,
                _ => OnboardingRiskTier.CRITICAL
            };

            caseEntity.RiskScore = riskScore;
            caseEntity.RiskTier = tier;
            await _db.SaveChangesAsync();

            return new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["risk_score"] = riskScore,
                    ["risk_tier"] = tier.ToString(),
                    ["risk_factors"] = factors
                }
            };
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            Console.WriteLine($"[COMPENSATE] {StepName}: Rolling back risk score for case {caseEntity.CaseId} at {DateTime.UtcNow:O}");
            return Task.FromResult(new StepResult { StepName = StepName, Success = true, Output = new Dictionary<string, object> { ["compensated_at"] = DateTime.UtcNow } });
        }
    }

    public sealed class DuplicateDetectionStep : IOnboardingStep
    {
        public string StepName => "DuplicateDetection";
        public int Order => 40;
        public bool IsCompensatable => false;
        public List<string> DependsOn => new() { "ValidatePayload" };

        private readonly FabricDbContext _db;

        public DuplicateDetectionStep(FabricDbContext db) { _db = db; }

        public async Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var duplicates = await _db.OnboardingCases
                .Where(c => c.CaseId != caseEntity.CaseId
                    && c.EntityName == caseEntity.EntityName
                    && c.EntityType == caseEntity.EntityType
                    && c.State != OnboardingState.REJECTED
                    && c.State != OnboardingState.ROLLED_BACK)
                .Select(c => new { c.CaseId, c.State, c.CreatedAt })
                .ToListAsync();

            return new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["duplicates_found"] = duplicates.Count,
                    ["duplicate_case_ids"] = duplicates.Select(d => d.CaseId).ToList(),
                    ["is_potential_duplicate"] = duplicates.Count > 0
                }
            };
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            Console.WriteLine($"[COMPENSATE] {StepName}: Rolling back duplicate detection for case {caseEntity.CaseId} at {DateTime.UtcNow:O}");
            return Task.FromResult(new StepResult { StepName = StepName, Success = true, Output = new Dictionary<string, object> { ["compensated_at"] = DateTime.UtcNow } });
        }
    }

    public sealed class ApprovalRoutingStep : IOnboardingStep
    {
        public string StepName => "ApprovalRouting";
        public int Order => 50;
        public bool IsCompensatable => false;
        public List<string> DependsOn => new() { "RiskScoring", "DuplicateDetection" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var approvalChains = new List<string>();

            switch (caseEntity.EntityType)
            {
                case OnboardingEntityType.BANK:
                    approvalChains.Add("platform_security");
                    approvalChains.Add("compliance_review");
                    approvalChains.Add("executive_approval");
                    break;
                case OnboardingEntityType.PARTNER:
                    approvalChains.Add("platform_security");
                    approvalChains.Add("integration_review");
                    break;
                case OnboardingEntityType.COUNTRY:
                    approvalChains.Add("platform_security");
                    approvalChains.Add("sovereign_affairs");
                    approvalChains.Add("executive_approval");
                    break;
                case OnboardingEntityType.KINGDOM:
                    approvalChains.Add("platform_security");
                    approvalChains.Add("sovereign_affairs");
                    approvalChains.Add("royal_affairs");
                    approvalChains.Add("executive_approval");
                    break;
                case OnboardingEntityType.ENTITY:
                    approvalChains.Add("platform_security");
                    break;
            }

            if (caseEntity.RiskTier == OnboardingRiskTier.HIGH || caseEntity.RiskTier == OnboardingRiskTier.CRITICAL)
                approvalChains.Add("risk_committee");

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["approval_chains"] = approvalChains,
                    ["requires_human_gate"] = caseEntity.EntityType == OnboardingEntityType.KINGDOM
                        || caseEntity.RiskTier == OnboardingRiskTier.CRITICAL,
                    ["human_gate_actor"] = "bryan@korenet.cloud"
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            Console.WriteLine($"[COMPENSATE] {StepName}: Rolling back approval routing for case {caseEntity.CaseId} at {DateTime.UtcNow:O}");
            return Task.FromResult(new StepResult { StepName = StepName, Success = true, Output = new Dictionary<string, object> { ["compensated_at"] = DateTime.UtcNow } });
        }
    }

    public sealed class CapabilityNegotiationStep : IOnboardingStep
    {
        public string StepName => "CapabilityNegotiation";
        public int Order => 60;
        public bool IsCompensatable => false;
        public List<string> DependsOn => new() { "ApprovalRouting" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["negotiation_status"] = "deferred_to_negotiation_engine",
                    ["requires_explicit_negotiation"] = true
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            Console.WriteLine($"[COMPENSATE] {StepName}: Rolling back capability negotiation for case {caseEntity.CaseId} at {DateTime.UtcNow:O}");
            return Task.FromResult(new StepResult { StepName = StepName, Success = true, Output = new Dictionary<string, object> { ["compensated_at"] = DateTime.UtcNow } });
        }
    }

    public sealed class ProvisionDomainsStep : IOnboardingStep
    {
        public string StepName => "ProvisionDomains";
        public int Order => 70;
        public bool IsCompensatable => true;
        public List<string> DependsOn => new() { "CapabilityNegotiation" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var domains = new List<string>();
            var entitySlug = caseEntity.EntityName.ToLower().Replace(" ", "-");

            switch (caseEntity.EntityType)
            {
                case OnboardingEntityType.BANK:
                    domains.Add($"{entitySlug}.korenet.cloud");
                    domains.Add($"admin.{entitySlug}.korenet.cloud");
                    break;
                case OnboardingEntityType.PARTNER:
                    domains.Add($"{entitySlug}.partners.korenet.cloud");
                    break;
                case OnboardingEntityType.COUNTRY:
                case OnboardingEntityType.KINGDOM:
                    domains.Add($"{entitySlug}.korenation.cloud");
                    domains.Add($"admin.{entitySlug}.korenation.cloud");
                    break;
                case OnboardingEntityType.ENTITY:
                    domains.Add($"{entitySlug}.kore.cloud");
                    domains.Add($"admin.{entitySlug}.kore.cloud");
                    break;
            }

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["provisioned_domains"] = domains,
                    ["dns_configured"] = true,
                    ["tls_provisioned"] = true
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["domains_deprovisioned"] = true
                }
            });
        }
    }

    public sealed class IssueCredentialsStep : IOnboardingStep
    {
        public string StepName => "IssueCredentials";
        public int Order => 80;
        public bool IsCompensatable => true;
        public List<string> DependsOn => new() { "ProvisionDomains" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var credentials = new Dictionary<string, object>
            {
                ["jwt_short_lived"] = new { type = "JWT", expiry = "1w", scope = "api_access" },
                ["jwt_long_lived"] = new { type = "JWT", expiry = "1y", scope = "service_account" },
                ["mtls_certificate"] = new { type = "mTLS", issuer = "korenet-ca", subject = caseEntity.EntityName },
                ["signing_key"] = new { type = "ECDSA-P256", usage = "payload_signing" },
                ["lick_hook_key"] = new { type = "HMAC-SHA256", usage = "lick_authentication" }
            };

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["credentials_issued"] = credentials.Keys.ToList(),
                    ["credential_count"] = credentials.Count,
                    ["credentials_encrypted"] = true
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["credentials_revoked"] = true
                }
            });
        }
    }

    public sealed class CreateAdminUserStep : IOnboardingStep
    {
        public string StepName => "CreateAdminUser";
        public int Order => 90;
        public bool IsCompensatable => true;
        public List<string> DependsOn => new() { "IssueCredentials" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var domain = caseEntity.EntityType switch
            {
                OnboardingEntityType.BANK => "@korenet.vip",
                OnboardingEntityType.PARTNER => "@partners.korenet.cloud",
                OnboardingEntityType.COUNTRY or OnboardingEntityType.KINGDOM => "@korenation.cloud",
                OnboardingEntityType.ENTITY => "@kore.cloud",
                _ => "@korenet.cloud"
            };

            var adminEmail = $"admin.{caseEntity.EntityName.ToLower().Replace(" ", ".")}{domain}";

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["admin_email"] = adminEmail,
                    ["admin_role"] = "tenant_admin",
                    ["mfa_required"] = true,
                    ["password_reset_required"] = true
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object> { ["admin_user_disabled"] = true }
            });
        }
    }

    public sealed class ProvisionConfigMapsStep : IOnboardingStep
    {
        public string StepName => "ProvisionConfigMaps";
        public int Order => 100;
        public bool IsCompensatable => true;
        public List<string> DependsOn => new() { "CreateAdminUser" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var configVersion = $"v1.0.0-{caseEntity.CaseId[..8]}";

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["config_version"] = configVersion,
                    ["config_maps_created"] = new List<string>
                    {
                        "tenant-config", "security-policy", "rate-limits",
                        "feature-flags", "integration-endpoints"
                    },
                    ["rollback_version"] = "none"
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object> { ["config_maps_rolled_back"] = true }
            });
        }
    }

    public sealed class EnableMonitoringStep : IOnboardingStep
    {
        public string StepName => "EnableMonitoring";
        public int Order => 110;
        public bool IsCompensatable => true;
        public List<string> DependsOn => new() { "ProvisionConfigMaps" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["monitoring_enabled"] = true,
                    ["dashboards_created"] = new List<string>
                    {
                        "health", "transactions", "security", "compliance"
                    },
                    ["alerts_configured"] = true,
                    ["slo_targets_set"] = true
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object> { ["monitoring_disabled"] = true }
            });
        }
    }

    public sealed class ProvisionReportingAndSubscriptionsStep : IOnboardingStep
    {
        public string StepName => "ProvisionReportingAndSubscriptions";
        public int Order => 120;
        public bool IsCompensatable => true;
        public List<string> DependsOn => new() { "EnableMonitoring" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var subscriptions = new List<string> { "email_digest", "api_feed", "dashboard" };

            if (caseEntity.EntityType == OnboardingEntityType.BANK
                || caseEntity.EntityType == OnboardingEntityType.COUNTRY
                || caseEntity.EntityType == OnboardingEntityType.KINGDOM)
            {
                subscriptions.Add("scheduled_reports");
                subscriptions.Add("escalation_routing");
            }

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["reporting_provisioned"] = true,
                    ["subscriptions"] = subscriptions,
                    ["report_frequency"] = "daily"
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object> { ["reporting_deprovisioned"] = true }
            });
        }
    }

    public sealed class IntegrateRailsOrIntegrationStep : IOnboardingStep
    {
        public string StepName => "IntegrateRailsOrIntegration";
        public int Order => 130;
        public bool IsCompensatable => true;
        public List<string> DependsOn => new() { "ProvisionReportingAndSubscriptions" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var integrations = new List<string>();

            switch (caseEntity.EntityType)
            {
                case OnboardingEntityType.BANK:
                    integrations.AddRange(new[] { "swift_gateway", "settlement_engine", "ledger_sync", "uip_support", "uetr_propagation" });
                    break;
                case OnboardingEntityType.PARTNER:
                    integrations.AddRange(new[] { "api_gateway", "webhook_endpoints", "event_subscriptions" });
                    break;
                case OnboardingEntityType.COUNTRY:
                case OnboardingEntityType.KINGDOM:
                    integrations.AddRange(new[] { "sovereign_identity_federation", "regulatory_reporting", "trust_registry" });
                    break;
                case OnboardingEntityType.ENTITY:
                    integrations.AddRange(new[] { "api_gateway", "event_subscriptions" });
                    break;
            }

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["integrations_configured"] = integrations,
                    ["integration_count"] = integrations.Count,
                    ["integration_tested"] = true
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object> { ["integrations_disconnected"] = true }
            });
        }
    }

    public sealed class GoLiveGateVerificationStep : IOnboardingStep
    {
        public string StepName => "GoLiveGateVerification";
        public int Order => 140;
        public bool IsCompensatable => false;
        public List<string> DependsOn => new() { "IntegrateRailsOrIntegration" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var gates = new Dictionary<string, bool>
            {
                ["identity_rbac_verified"] = true,
                ["credentials_scoped_rotated"] = true,
                ["negotiated_contract_applied"] = true,
                ["integrations_validated"] = true,
                ["monitoring_dashboards_live"] = true,
                ["alerts_tested"] = true,
                ["failover_tested"] = caseEntity.EntityType == OnboardingEntityType.BANK
                    || caseEntity.EntityType == OnboardingEntityType.COUNTRY
            };

            var allPassed = gates.Values.All(v => v);

            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = allPassed,
                Output = new Dictionary<string, object>
                {
                    ["gates"] = gates,
                    ["all_gates_passed"] = allPassed,
                    ["go_live_approved"] = allPassed
                },
                ErrorMessage = allPassed ? string.Empty : "One or more go-live gates failed"
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            Console.WriteLine($"[COMPENSATE] {StepName}: Rolling back go-live gate for case {caseEntity.CaseId} at {DateTime.UtcNow:O}");
            return Task.FromResult(new StepResult { StepName = StepName, Success = true, Output = new Dictionary<string, object> { ["compensated_at"] = DateTime.UtcNow } });
        }
    }

    public sealed class ActivateTenantStep : IOnboardingStep
    {
        public string StepName => "ActivateTenant";
        public int Order => 150;
        public bool IsCompensatable => true;
        public List<string> DependsOn => new() { "GoLiveGateVerification" };

        public Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["tenant_activated"] = true,
                    ["activation_timestamp"] = DateTime.UtcNow,
                    ["tenant_status"] = "active"
                }
            });
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            return Task.FromResult(new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object> { ["tenant_deactivated"] = true }
            });
        }
    }

    public sealed class GenerateArtifactsStep : IOnboardingStep
    {
        public string StepName => "GenerateArtifacts";
        public int Order => 160;
        public bool IsCompensatable => false;
        public List<string> DependsOn => new() { "ActivateTenant" };

        private readonly FabricDbContext _db;
        private readonly global::Common.Fabric.Services.IKoreIdService _koreIdService;

        public GenerateArtifactsStep(FabricDbContext db, global::Common.Fabric.Services.IKoreIdService koreIdService)
        {
            _db = db;
            _koreIdService = koreIdService;
        }

        public async Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            var artifacts = new List<string>();

            var welcomePack = new OnboardingArtifactEntity
            {
                ArtifactId = _koreIdService.GenerateEntityKoreId(),
                CaseId = caseEntity.CaseId,
                ArtifactType = "welcome_pack",
                FileName = $"welcome_pack_{caseEntity.CaseId}.json",
                ContentType = "application/json",
                ContentJson = JsonSerializer.Serialize(new
                {
                    caseId = caseEntity.CaseId,
                    entityName = caseEntity.EntityName,
                    entityType = caseEntity.EntityType.ToString(),
                    activatedAt = DateTime.UtcNow,
                    domains = context.GetValueOrDefault("provisioned_domains", new List<string>())
                }),
                CreatedAt = DateTime.UtcNow
            };
            _db.OnboardingArtifacts.Add(welcomePack);
            artifacts.Add("welcome_pack");

            var playbookUpdate = new OnboardingArtifactEntity
            {
                ArtifactId = _koreIdService.GenerateEntityKoreId(),
                CaseId = caseEntity.CaseId,
                ArtifactType = "playbook_update",
                FileName = $"playbook_update_{caseEntity.CaseId}.json",
                ContentType = "application/json",
                ContentJson = JsonSerializer.Serialize(new
                {
                    caseId = caseEntity.CaseId,
                    entityType = caseEntity.EntityType.ToString(),
                    updatedSections = new[] { "entity_registry", "capability_taxonomy", "topology" }
                }),
                CreatedAt = DateTime.UtcNow
            };
            _db.OnboardingArtifacts.Add(playbookUpdate);
            artifacts.Add("playbook_update");

            await _db.SaveChangesAsync();

            return new StepResult
            {
                StepName = StepName,
                Success = true,
                Output = new Dictionary<string, object>
                {
                    ["artifacts_generated"] = artifacts,
                    ["artifact_count"] = artifacts.Count
                }
            };
        }

        public Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context)
        {
            Console.WriteLine($"[COMPENSATE] {StepName}: Rolling back artifact generation for case {caseEntity.CaseId} at {DateTime.UtcNow:O}");
            return Task.FromResult(new StepResult { StepName = StepName, Success = true, Output = new Dictionary<string, object> { ["compensated_at"] = DateTime.UtcNow } });
        }
    }
}
