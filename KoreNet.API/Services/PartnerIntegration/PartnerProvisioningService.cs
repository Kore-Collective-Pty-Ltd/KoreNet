using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerProvisioningService
    {
        Task<PartnerProvisionResult> ProvisionPartnerAsync(string applicationId);
        Task<PartnerCredentialResult> IssueCredentialsAsync(string partnerId, string credentialType);
        Task<PartnerCredentialResult> RotateCredentialAsync(string credentialId);
        Task RevokeCredentialAsync(string credentialId, string reason);
        Task SuspendPartnerAsync(string partnerId, string reason);
        Task ReactivatePartnerAsync(string partnerId);
    }

    public class PartnerProvisionResult
    {
        public bool Success { get; set; }
        public string PartnerId { get; set; } = string.Empty;
        public string ApiKeyId { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public string WebhookSecret { get; set; } = string.Empty;
        public string SigningKeyPublic { get; set; } = string.Empty;
        public string SandboxEndpoint { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class PartnerCredentialResult
    {
        public bool Success { get; set; }
        public string CredentialId { get; set; } = string.Empty;
        public string CredentialType { get; set; } = string.Empty;
        public string Value { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class PartnerProvisioningService : IPartnerProvisioningService
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PartnerProvisioningService> _logger;

        public PartnerProvisioningService(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<PartnerProvisioningService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<PartnerProvisionResult> ProvisionPartnerAsync(string applicationId)
        {
            var application = await _db.PartnerApplications
                .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (application == null)
                return new PartnerProvisionResult { Success = false, Message = "Application not found" };

            if (application.Status != "validated" && application.Status != "provisioning")
                return new PartnerProvisionResult { Success = false, Message = $"Application in {application.Status} state, cannot provision" };

            var partnerId = _koreIdService.GenerateEntityKoreId();
            var apiKey = GenerateApiKey();
            var webhookSecret = GenerateSecureToken(32);
            var signingKeyPair = GenerateSigningKeyPair();

            var partner = new PartnerEntity
            {
                PartnerId = partnerId,
                ApplicationId = applicationId,
                OrganizationName = application.OrganizationName,
                IntegrationType = application.IntegrationType,
                Status = "active",
                Tier = "standard",
                ApiCredentials = JsonSerializer.Serialize(new { apiKeyId = _koreIdService.GenerateEntityKoreId() }),
                WebhookEndpoints = "[]",
                SigningKeys = JsonSerializer.Serialize(new { publicKey = signingKeyPair.publicKey, algorithm = "ECDSA-P256" }),
                AllowedScopes = application.RequestedPermissions,
                RateLimits = JsonSerializer.Serialize(new { requestsPerMinute = 100, requestsPerHour = 5000, requestsPerDay = 50000 }),
                IpAllowlist = application.IpRanges,
                ContactMatrix = application.ContactMatrix,
                CompliancePosture = application.CompliancePosture,
                SandboxEnabled = true,
                SandboxEndpoint = $"https://sandbox.partners.korenet.cloud/v1/{partnerId}",
                CreatedAt = DateTime.UtcNow,
                ActivatedAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"{partnerId}:{applicationId}:{DateTime.UtcNow:O}")
            };

            _db.Partners.Add(partner);

            var apiKeyCredential = new PartnerCredentialEntity
            {
                CredentialId = _koreIdService.GenerateEntityKoreId(),
                PartnerId = partnerId,
                CredentialType = "api_key",
                CredentialValue = ComputeHash(apiKey),
                Metadata = JsonSerializer.Serialize(new { prefix = apiKey[..8] }),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddYears(1),
                AuditHash = ComputeHash($"api_key:{partnerId}:{DateTime.UtcNow:O}")
            };
            _db.PartnerCredentials.Add(apiKeyCredential);

            var jwtCredential = new PartnerCredentialEntity
            {
                CredentialId = _koreIdService.GenerateEntityKoreId(),
                PartnerId = partnerId,
                CredentialType = "jwt_token",
                CredentialValue = "issued",
                Metadata = JsonSerializer.Serialize(new { shortLived = "7d", longLived = "365d" }),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddDays(7),
                AuditHash = ComputeHash($"jwt:{partnerId}:{DateTime.UtcNow:O}")
            };
            _db.PartnerCredentials.Add(jwtCredential);

            var webhookCredential = new PartnerCredentialEntity
            {
                CredentialId = _koreIdService.GenerateEntityKoreId(),
                PartnerId = partnerId,
                CredentialType = "webhook_secret",
                CredentialValue = ComputeHash(webhookSecret),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"webhook:{partnerId}:{DateTime.UtcNow:O}")
            };
            _db.PartnerCredentials.Add(webhookCredential);

            var signingCredential = new PartnerCredentialEntity
            {
                CredentialId = _koreIdService.GenerateEntityKoreId(),
                PartnerId = partnerId,
                CredentialType = "signing_key",
                CredentialValue = signingKeyPair.publicKey,
                Metadata = JsonSerializer.Serialize(new { algorithm = "ECDSA-P256" }),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"signing:{partnerId}:{DateTime.UtcNow:O}")
            };
            _db.PartnerCredentials.Add(signingCredential);

            application.Status = "activated";
            application.PartnerId = partnerId;
            application.ActivatedAt = DateTime.UtcNow;
            application.UpdatedAt = DateTime.UtcNow;

            _db.PartnerApplicationStateTransitions.Add(new PartnerApplicationStateTransitionEntity
            {
                ApplicationId = applicationId,
                FromStatus = "provisioning",
                ToStatus = "activated",
                TriggeredBy = "system:provisioning_engine",
                Reason = "Partner provisioned successfully",
                AuditHash = ComputeHash($"transition:{applicationId}:activated:{DateTime.UtcNow:O}"),
                TransitionedAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_provisioned", new
            {
                partnerId,
                applicationId,
                organizationName = application.OrganizationName,
                integrationType = application.IntegrationType
            });

            _logger.LogInformation("Partner provisioned: {PartnerId} for {Organization}",
                partnerId, application.OrganizationName);

            return new PartnerProvisionResult
            {
                Success = true,
                PartnerId = partnerId,
                ApiKeyId = apiKeyCredential.CredentialId,
                ApiKey = apiKey,
                WebhookSecret = webhookSecret,
                SigningKeyPublic = signingKeyPair.publicKey,
                SandboxEndpoint = partner.SandboxEndpoint,
                Message = "Partner provisioned successfully"
            };
        }

        public async Task<PartnerCredentialResult> IssueCredentialsAsync(string partnerId, string credentialType)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null)
                return new PartnerCredentialResult { Success = false, Message = "Partner not found" };

            var value = credentialType switch
            {
                "api_key" => GenerateApiKey(),
                "jwt_token" => GenerateSecureToken(64),
                "webhook_secret" => GenerateSecureToken(32),
                "mtls_certificate" => "mtls_cert_placeholder",
                "signing_key" => GenerateSigningKeyPair().publicKey,
                _ => throw new ArgumentException($"Unknown credential type: {credentialType}")
            };

            var expiresAt = credentialType switch
            {
                "jwt_token" => DateTime.UtcNow.AddDays(7),
                "api_key" => DateTime.UtcNow.AddYears(1),
                _ => DateTime.UtcNow.AddYears(1)
            };

            var credential = new PartnerCredentialEntity
            {
                CredentialId = _koreIdService.GenerateEntityKoreId(),
                PartnerId = partnerId,
                CredentialType = credentialType,
                CredentialValue = credentialType == "signing_key" ? value : ComputeHash(value),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = expiresAt,
                AuditHash = ComputeHash($"{credentialType}:{partnerId}:{DateTime.UtcNow:O}")
            };

            _db.PartnerCredentials.Add(credential);
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_credential_issued", new { partnerId, credentialType, credentialId = credential.CredentialId });

            return new PartnerCredentialResult
            {
                Success = true,
                CredentialId = credential.CredentialId,
                CredentialType = credentialType,
                Value = value,
                ExpiresAt = expiresAt,
                Message = $"{credentialType} credential issued"
            };
        }

        public async Task<PartnerCredentialResult> RotateCredentialAsync(string credentialId)
        {
            var credential = await _db.PartnerCredentials.FirstOrDefaultAsync(c => c.CredentialId == credentialId);
            if (credential == null)
                return new PartnerCredentialResult { Success = false, Message = "Credential not found" };

            credential.Status = "rotated";
            credential.RevokedAt = DateTime.UtcNow;

            var result = await IssueCredentialsAsync(credential.PartnerId, credential.CredentialType);
            credential.LastRotatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_credential_rotated", new { credentialId, partnerId = credential.PartnerId });

            return result;
        }

        public async Task RevokeCredentialAsync(string credentialId, string reason)
        {
            var credential = await _db.PartnerCredentials.FirstOrDefaultAsync(c => c.CredentialId == credentialId);
            if (credential == null) return;

            credential.Status = "revoked";
            credential.RevokedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_credential_revoked", new { credentialId, reason, partnerId = credential.PartnerId });
        }

        public async Task SuspendPartnerAsync(string partnerId, string reason)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null) return;

            partner.Status = "suspended";
            partner.SuspendedAt = DateTime.UtcNow;
            partner.UpdatedAt = DateTime.UtcNow;

            var credentials = await _db.PartnerCredentials
                .Where(c => c.PartnerId == partnerId && c.Status == "active")
                .ToListAsync();
            foreach (var cred in credentials)
            {
                cred.Status = "suspended";
            }

            await _db.SaveChangesAsync();
            await _auditTrail.LogAsync("partner_suspended", new { partnerId, reason });
        }

        public async Task ReactivatePartnerAsync(string partnerId)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null) return;

            partner.Status = "active";
            partner.SuspendedAt = null;
            partner.UpdatedAt = DateTime.UtcNow;

            var credentials = await _db.PartnerCredentials
                .Where(c => c.PartnerId == partnerId && c.Status == "suspended")
                .ToListAsync();
            foreach (var cred in credentials)
            {
                cred.Status = "active";
            }

            await _db.SaveChangesAsync();
            await _auditTrail.LogAsync("partner_reactivated", new { partnerId });
        }

        private static string GenerateApiKey()
        {
            var keyBytes = RandomNumberGenerator.GetBytes(32);
            return $"kp_{Convert.ToBase64String(keyBytes).Replace("+", "").Replace("/", "").Replace("=", "")}";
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
