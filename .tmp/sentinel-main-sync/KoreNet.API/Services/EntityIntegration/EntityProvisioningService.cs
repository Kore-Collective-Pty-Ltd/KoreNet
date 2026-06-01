using System;
using System.Collections.Generic;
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
using KoreNet.API.Models.EntityIntegration;

namespace KoreNet.API.Services.EntityIntegration
{
    public interface IEntityProvisioningService
    {
        Task<EntityProvisionResult> ProvisionEntityAsync(string applicationId);
        Task<EntityCredentialResult> IssueCredentialsAsync(string entityId, string credentialType);
        Task<EntityCredentialResult> RotateCredentialAsync(string credentialId);
        Task RevokeCredentialAsync(string credentialId, string reason);
        Task SuspendEntityAsync(string entityId, string reason);
        Task ReactivateEntityAsync(string entityId);
    }

    public class EntityProvisionResult
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public string PrimaryDomain { get; set; } = string.Empty;
        public string AdminDomain { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class EntityCredentialResult
    {
        public bool Success { get; set; }
        public string CredentialId { get; set; } = string.Empty;
        public string CredentialType { get; set; } = string.Empty;
        public string Value { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class EntityProvisioningService : IEntityProvisioningService
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<EntityProvisioningService> _logger;

        public EntityProvisioningService(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<EntityProvisioningService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<EntityProvisionResult> ProvisionEntityAsync(string applicationId)
        {
            var existingEntity = await _db.Entities
                .AsNoTracking()
                .FirstOrDefaultAsync(e => e.ApplicationId == applicationId);
            if (existingEntity != null)
            {
                return new EntityProvisionResult
                {
                    Success = true,
                    EntityId = existingEntity.EntityId,
                    PrimaryDomain = existingEntity.PrimaryDomain,
                    AdminDomain = existingEntity.AdminDomain,
                    Message = "Entity already provisioned"
                };
            }

            var application = await _db.EntityApplications
                .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (application == null)
                return new EntityProvisionResult { Success = false, Message = "Application not found" };

            if (application.Status != "validated" && application.Status != "provisioning")
                return new EntityProvisionResult { Success = false, Message = $"Application in {application.Status} state, cannot provision" };

            var entityId = _koreIdService.GenerateEntityKoreId();
            var entitySlug = application.EntityName.ToLower().Replace(" ", "-").Replace(".", "");
            var signingKeyPair = GenerateSigningKeyPair();
            var permissionTemplate = GetPermissionTemplateForClass(application.EntityClass);
            var monitoringThresholds = GetMonitoringThresholdsForClass(application.EntityClass);
            var approvalRequirements = GetApprovalRequirementsForClass(application.EntityClass);
            var riskModel = GetRiskModelForClass(application.EntityClass);

            var entity = new EntityEntity
            {
                EntityId = entityId,
                ApplicationId = applicationId,
                EntityName = application.EntityName,
                EntityClass = application.EntityClass,
                Status = "active",
                Tier = DetermineEntityTier(application.EntityClass),
                PrimaryDomain = $"{entitySlug}.kore.cloud",
                AdminDomain = $"admin.{entitySlug}.kore.cloud",
                ApiCredentials = JsonSerializer.Serialize(new { apiKeyId = _koreIdService.GenerateEntityKoreId() }),
                SigningKeys = JsonSerializer.Serialize(new { publicKey = signingKeyPair.publicKey, algorithm = "ECDSA-P256" }),
                AllowedScopes = application.RequestedPermissions,
                RateLimits = JsonSerializer.Serialize(GetRateLimitsForClass(application.EntityClass)),
                IpAllowlist = application.IpRanges,
                PermissionTemplate = JsonSerializer.Serialize(permissionTemplate),
                Contacts = application.Contacts,
                IntegrationConfig = JsonSerializer.Serialize(new { defaultProtocol = "api", formats = new[] { "json", "xml", "iso20022" } }),
                CompliancePosture = application.CompliancePosture,
                SlaRules = JsonSerializer.Serialize(new { defaultSla = "99.9%", responseTime = "500ms", uptimeTarget = "99.95%" }),
                RoutingLogic = JsonSerializer.Serialize(new { strategy = "priority", fallbackEnabled = true }),
                MonitoringThresholds = JsonSerializer.Serialize(monitoringThresholds),
                ApprovalRequirements = JsonSerializer.Serialize(approvalRequirements),
                RiskModel = JsonSerializer.Serialize(riskModel),
                DirectoryListed = true,
                CreatedAt = DateTime.UtcNow,
                ActivatedAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"{entityId}:{applicationId}:{DateTime.UtcNow:O}")
            };

            _db.Entities.Add(entity);

            var jwtCredential = new EntityCredentialEntity
            {
                CredentialId = _koreIdService.GenerateEntityKoreId(),
                EntityId = entityId,
                CredentialType = "jwt_token",
                CredentialValue = "issued",
                Metadata = JsonSerializer.Serialize(new { shortLived = "7d", longLived = "365d" }),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddDays(7),
                AuditHash = ComputeHash($"jwt:{entityId}:{DateTime.UtcNow:O}")
            };
            _db.EntityCredentials.Add(jwtCredential);

            var mtlsCredential = new EntityCredentialEntity
            {
                CredentialId = _koreIdService.GenerateEntityKoreId(),
                EntityId = entityId,
                CredentialType = "mtls_certificate",
                CredentialValue = "issued",
                Metadata = JsonSerializer.Serialize(new { cn = $"{entitySlug}.kore.cloud", algorithm = "RSA-2048", issuer = "KoreNet-CA" }),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddYears(2),
                AuditHash = ComputeHash($"mtls:{entityId}:{DateTime.UtcNow:O}")
            };
            _db.EntityCredentials.Add(mtlsCredential);

            var signingCredential = new EntityCredentialEntity
            {
                CredentialId = _koreIdService.GenerateEntityKoreId(),
                EntityId = entityId,
                CredentialType = "signing_key",
                CredentialValue = signingKeyPair.publicKey,
                Metadata = JsonSerializer.Serialize(new { algorithm = "ECDSA-P256" }),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"signing:{entityId}:{DateTime.UtcNow:O}")
            };
            _db.EntityCredentials.Add(signingCredential);

            application.Status = "active";
            application.EntityId = entityId;
            application.ActivatedAt = DateTime.UtcNow;
            application.UpdatedAt = DateTime.UtcNow;

            _db.EntityApplicationStateTransitions.Add(new EntityApplicationStateTransitionEntity
            {
                ApplicationId = applicationId,
                FromStatus = "provisioning",
                ToStatus = "active",
                TriggeredBy = "system:entity_provisioning_engine",
                Reason = "Entity provisioned successfully",
                AuditHash = ComputeHash($"transition:{applicationId}:active:{DateTime.UtcNow:O}"),
                TransitionedAt = DateTime.UtcNow
            });

            _db.EntityAuditTrail.Add(new EntityAuditTrailEntity
            {
                EntityId = entityId,
                EventType = "entity_provisioned",
                Actor = "system:entity_provisioning_engine",
                EventData = JsonSerializer.Serialize(new
                {
                    entityId,
                    applicationId,
                    entityName = application.EntityName,
                    entityClass = application.EntityClass,
                    primaryDomain = entity.PrimaryDomain,
                    adminDomain = entity.AdminDomain
                }),
                CorrelationId = applicationId,
                AuditHash = ComputeHash($"audit:{entityId}:provisioned:{DateTime.UtcNow:O}"),
                IsImmutable = true,
                OccurredAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("entity_provisioned", new
            {
                entityId,
                applicationId,
                entityName = application.EntityName,
                entityClass = application.EntityClass,
                primaryDomain = entity.PrimaryDomain,
                adminDomain = entity.AdminDomain
            });

            _logger.LogInformation("Entity provisioned: {EntityId} ({EntityName}) class={EntityClass} domain={Domain}",
                entityId, application.EntityName, application.EntityClass, entity.PrimaryDomain);

            return new EntityProvisionResult
            {
                Success = true,
                EntityId = entityId,
                PrimaryDomain = entity.PrimaryDomain,
                AdminDomain = entity.AdminDomain,
                Message = "Entity provisioned successfully"
            };
        }

        public async Task<EntityCredentialResult> IssueCredentialsAsync(string entityId, string credentialType)
        {
            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null)
                return new EntityCredentialResult { Success = false, Message = "Entity not found" };

            var value = credentialType switch
            {
                "api_key" => GenerateApiKey(),
                "jwt_token" => GenerateSecureToken(64),
                "mtls_certificate" => "mtls_cert_issued",
                "signing_key" => GenerateSigningKeyPair().publicKey,
                _ => throw new ArgumentException($"Unknown credential type: {credentialType}")
            };

            var expiresAt = credentialType switch
            {
                "jwt_token" => DateTime.UtcNow.AddDays(7),
                "api_key" => DateTime.UtcNow.AddYears(1),
                "mtls_certificate" => DateTime.UtcNow.AddYears(2),
                _ => DateTime.UtcNow.AddYears(1)
            };

            var credential = new EntityCredentialEntity
            {
                CredentialId = _koreIdService.GenerateEntityKoreId(),
                EntityId = entityId,
                CredentialType = credentialType,
                CredentialValue = credentialType == "signing_key" ? value : ComputeHash(value),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = expiresAt,
                AuditHash = ComputeHash($"{credentialType}:{entityId}:{DateTime.UtcNow:O}")
            };

            _db.EntityCredentials.Add(credential);
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("entity_credential_issued", new { entityId, credentialType, credentialId = credential.CredentialId });

            return new EntityCredentialResult
            {
                Success = true,
                CredentialId = credential.CredentialId,
                CredentialType = credentialType,
                Value = value,
                ExpiresAt = expiresAt,
                Message = $"{credentialType} credential issued"
            };
        }

        public async Task<EntityCredentialResult> RotateCredentialAsync(string credentialId)
        {
            var credential = await _db.EntityCredentials.FirstOrDefaultAsync(c => c.CredentialId == credentialId);
            if (credential == null)
                return new EntityCredentialResult { Success = false, Message = "Credential not found" };

            credential.Status = "rotated";
            credential.RevokedAt = DateTime.UtcNow;

            var result = await IssueCredentialsAsync(credential.EntityId, credential.CredentialType);
            credential.LastRotatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("entity_credential_rotated", new { credentialId, entityId = credential.EntityId });

            return result;
        }

        public async Task RevokeCredentialAsync(string credentialId, string reason)
        {
            var credential = await _db.EntityCredentials.FirstOrDefaultAsync(c => c.CredentialId == credentialId);
            if (credential == null) return;

            credential.Status = "revoked";
            credential.RevokedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("entity_credential_revoked", new { credentialId, reason, entityId = credential.EntityId });
        }

        public async Task SuspendEntityAsync(string entityId, string reason)
        {
            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null) return;

            entity.Status = "suspended";
            entity.SuspendedAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;

            var credentials = await _db.EntityCredentials
                .Where(c => c.EntityId == entityId && c.Status == "active")
                .ToListAsync();
            foreach (var cred in credentials)
            {
                cred.Status = "suspended";
            }

            await _db.SaveChangesAsync();
            await _auditTrail.LogAsync("entity_suspended", new { entityId, reason });
        }

        public async Task ReactivateEntityAsync(string entityId)
        {
            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null) return;

            entity.Status = "active";
            entity.SuspendedAt = null;
            entity.UpdatedAt = DateTime.UtcNow;

            var credentials = await _db.EntityCredentials
                .Where(c => c.EntityId == entityId && c.Status == "suspended")
                .ToListAsync();
            foreach (var cred in credentials)
            {
                cred.Status = "active";
            }

            await _db.SaveChangesAsync();
            await _auditTrail.LogAsync("entity_reactivated", new { entityId });
        }

        private static Dictionary<string, object> GetPermissionTemplateForClass(string entityClass)
        {
            return entityClass switch
            {
                EntityClassConstants.CoreEntity => new Dictionary<string, object>
                {
                    ["infra"] = new[] { "full_access" },
                    ["settlement"] = new[] { "read", "write", "approve" },
                    ["monitoring"] = new[] { "full_access" },
                    ["governance"] = new[] { "read", "write", "approve" },
                    ["compliance"] = new[] { "full_access" }
                },
                EntityClassConstants.FinancialEntity => new Dictionary<string, object>
                {
                    ["settlement"] = new[] { "read", "write", "execute" },
                    ["liquidity"] = new[] { "read", "write", "manage" },
                    ["clearing"] = new[] { "read", "write", "execute" },
                    ["monitoring"] = new[] { "read" },
                    ["compliance"] = new[] { "read", "report" }
                },
                EntityClassConstants.InfrastructureEntity => new Dictionary<string, object>
                {
                    ["routing"] = new[] { "read", "write", "configure" },
                    ["processing"] = new[] { "read", "write", "execute" },
                    ["monitoring"] = new[] { "read", "write" },
                    ["network"] = new[] { "read", "write", "configure" }
                },
                EntityClassConstants.RegulatedEntity => new Dictionary<string, object>
                {
                    ["reporting"] = new[] { "read", "write", "submit" },
                    ["audit"] = new[] { "read", "generate" },
                    ["compliance"] = new[] { "read", "write", "certify" },
                    ["monitoring"] = new[] { "read" }
                },
                EntityClassConstants.ConsortiumEntity => new Dictionary<string, object>
                {
                    ["governance"] = new[] { "read", "vote" },
                    ["settlement"] = new[] { "read", "write" },
                    ["monitoring"] = new[] { "read" },
                    ["compliance"] = new[] { "read" }
                },
                EntityClassConstants.ServiceEntity => new Dictionary<string, object>
                {
                    ["data"] = new[] { "read", "query" },
                    ["analytics"] = new[] { "read", "generate" },
                    ["monitoring"] = new[] { "read" },
                    ["support"] = new[] { "read", "write" }
                },
                _ => new Dictionary<string, object>
                {
                    ["monitoring"] = new[] { "read" }
                }
            };
        }

        private static object GetMonitoringThresholdsForClass(string entityClass)
        {
            return entityClass switch
            {
                EntityClassConstants.CoreEntity => new { latencyMs = 100, errorRate = 0.001, uptimeTarget = 99.99, alertOnAnomaly = true },
                EntityClassConstants.FinancialEntity => new { latencyMs = 200, errorRate = 0.005, uptimeTarget = 99.95, alertOnAnomaly = true },
                EntityClassConstants.InfrastructureEntity => new { latencyMs = 50, errorRate = 0.001, uptimeTarget = 99.99, alertOnAnomaly = true },
                EntityClassConstants.RegulatedEntity => new { latencyMs = 500, errorRate = 0.01, uptimeTarget = 99.9, alertOnAnomaly = true },
                EntityClassConstants.ConsortiumEntity => new { latencyMs = 500, errorRate = 0.01, uptimeTarget = 99.9, alertOnAnomaly = false },
                EntityClassConstants.ServiceEntity => new { latencyMs = 1000, errorRate = 0.02, uptimeTarget = 99.5, alertOnAnomaly = false },
                _ => new { latencyMs = 500, errorRate = 0.01, uptimeTarget = 99.9, alertOnAnomaly = false }
            };
        }

        private static object GetApprovalRequirementsForClass(string entityClass)
        {
            return entityClass switch
            {
                EntityClassConstants.CoreEntity => new { configChange = "dual_approval", credentialRotation = "single_approval", suspension = "executive_approval" },
                EntityClassConstants.FinancialEntity => new { configChange = "dual_approval", credentialRotation = "single_approval", suspension = "compliance_approval" },
                EntityClassConstants.InfrastructureEntity => new { configChange = "single_approval", credentialRotation = "auto", suspension = "ops_approval" },
                EntityClassConstants.RegulatedEntity => new { configChange = "compliance_approval", credentialRotation = "single_approval", suspension = "regulatory_approval" },
                EntityClassConstants.ConsortiumEntity => new { configChange = "consortium_vote", credentialRotation = "single_approval", suspension = "governance_approval" },
                EntityClassConstants.ServiceEntity => new { configChange = "single_approval", credentialRotation = "auto", suspension = "ops_approval" },
                _ => new { configChange = "single_approval", credentialRotation = "single_approval", suspension = "single_approval" }
            };
        }

        private static object GetRiskModelForClass(string entityClass)
        {
            return entityClass switch
            {
                EntityClassConstants.CoreEntity => new { baseRisk = "critical", reviewFrequency = "weekly", incidentThreshold = 1 },
                EntityClassConstants.FinancialEntity => new { baseRisk = "high", reviewFrequency = "weekly", incidentThreshold = 2 },
                EntityClassConstants.InfrastructureEntity => new { baseRisk = "high", reviewFrequency = "biweekly", incidentThreshold = 2 },
                EntityClassConstants.RegulatedEntity => new { baseRisk = "medium", reviewFrequency = "monthly", incidentThreshold = 3 },
                EntityClassConstants.ConsortiumEntity => new { baseRisk = "medium", reviewFrequency = "monthly", incidentThreshold = 5 },
                EntityClassConstants.ServiceEntity => new { baseRisk = "low", reviewFrequency = "quarterly", incidentThreshold = 10 },
                _ => new { baseRisk = "medium", reviewFrequency = "monthly", incidentThreshold = 5 }
            };
        }

        private static object GetRateLimitsForClass(string entityClass)
        {
            return entityClass switch
            {
                EntityClassConstants.CoreEntity => new { requestsPerMinute = 10000, requestsPerHour = 500000, requestsPerDay = 5000000 },
                EntityClassConstants.FinancialEntity => new { requestsPerMinute = 5000, requestsPerHour = 200000, requestsPerDay = 2000000 },
                EntityClassConstants.InfrastructureEntity => new { requestsPerMinute = 10000, requestsPerHour = 500000, requestsPerDay = 5000000 },
                EntityClassConstants.RegulatedEntity => new { requestsPerMinute = 1000, requestsPerHour = 50000, requestsPerDay = 500000 },
                EntityClassConstants.ConsortiumEntity => new { requestsPerMinute = 500, requestsPerHour = 25000, requestsPerDay = 250000 },
                EntityClassConstants.ServiceEntity => new { requestsPerMinute = 2000, requestsPerHour = 100000, requestsPerDay = 1000000 },
                _ => new { requestsPerMinute = 100, requestsPerHour = 5000, requestsPerDay = 50000 }
            };
        }

        private static string DetermineEntityTier(string entityClass)
        {
            return entityClass switch
            {
                EntityClassConstants.CoreEntity => "platinum",
                EntityClassConstants.FinancialEntity => "gold",
                EntityClassConstants.InfrastructureEntity => "platinum",
                EntityClassConstants.RegulatedEntity => "gold",
                EntityClassConstants.ConsortiumEntity => "silver",
                EntityClassConstants.ServiceEntity => "standard",
                _ => "standard"
            };
        }

        private static string GenerateApiKey()
        {
            var keyBytes = RandomNumberGenerator.GetBytes(32);
            return $"ke_{Convert.ToBase64String(keyBytes).Replace("+", "").Replace("/", "").Replace("=", "")}";
        }

        private static string GenerateSecureToken(int byteLength)
        {
            var bytes = RandomNumberGenerator.GetBytes(byteLength);
            return Convert.ToHexString(bytes).ToLower();
        }

        private static (string publicKey, string privateKey) GenerateSigningKeyPair()
        {
            using var ecdsa = ECDsa.Create(ECCurve.NamedCurves.nistP256);
            var publicKey = Convert.ToBase64String(ecdsa.ExportSubjectPublicKeyInfo());
            var privateKey = Convert.ToBase64String(ecdsa.ExportECPrivateKey());
            return (publicKey, privateKey);
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }
    }
}
