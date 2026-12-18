using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationCredentialService : INationCredentialService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<NationCredentialService> _logger;

        public NationCredentialService(FabricDbContext db, ILogger<NationCredentialService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<List<string>> IssueCredentialsAsync(string tenantId, string entityType, int jwtValidityDays, bool mtlsEnabled)
        {
            var issuedCredentials = new List<string>();

            var jwtCredId = $"NCRD-{Guid.NewGuid():N}"[..32];
            _db.NationTenantCredentials.Add(new NationTenantCredentialEntity
            {
                CredentialId = jwtCredId,
                TenantId = tenantId,
                CredentialType = "jwt",
                CredentialPurpose = "api_authentication",
                TrustRoot = "government",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddDays(jwtValidityDays),
                Metadata = JsonSerializer.Serialize(new { validityDays = jwtValidityDays, algorithm = "HS256" })
            });
            issuedCredentials.Add($"JWT ({jwtValidityDays}d validity)");

            if (mtlsEnabled)
            {
                var mtlsCredId = $"NCRD-{Guid.NewGuid():N}"[..32];
                _db.NationTenantCredentials.Add(new NationTenantCredentialEntity
                {
                    CredentialId = mtlsCredId,
                    TenantId = tenantId,
                    CredentialType = "mtls",
                    CredentialPurpose = "integration_authentication",
                    TrustRoot = "government",
                    IssuedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddYears(1),
                    Metadata = JsonSerializer.Serialize(new { keySize = 4096, algorithm = "RSA" })
                });
                issuedCredentials.Add("mTLS certificate");
            }

            var signingKeyCredId = $"NCRD-{Guid.NewGuid():N}"[..32];
            _db.NationTenantCredentials.Add(new NationTenantCredentialEntity
            {
                CredentialId = signingKeyCredId,
                TenantId = tenantId,
                CredentialType = "signing_key",
                CredentialPurpose = "sovereign_signing",
                TrustRoot = "government",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddYears(2),
                Metadata = JsonSerializer.Serialize(new { keyType = "ECDSA", curve = "P-256", purpose = "LICK-style signing" })
            });
            issuedCredentials.Add("Sovereign signing key (Gov CA)");

            if (entityType == "kingdom")
            {
                var royalJwtCredId = $"NCRD-{Guid.NewGuid():N}"[..32];
                _db.NationTenantCredentials.Add(new NationTenantCredentialEntity
                {
                    CredentialId = royalJwtCredId,
                    TenantId = tenantId,
                    CredentialType = "jwt",
                    CredentialPurpose = "royal_api_authentication",
                    TrustRoot = "royal",
                    IssuedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddDays(jwtValidityDays),
                    Metadata = JsonSerializer.Serialize(new { validityDays = jwtValidityDays, algorithm = "HS256", chain = "royal" })
                });
                issuedCredentials.Add($"Royal JWT ({jwtValidityDays}d validity)");
            }

            await _db.SaveChangesAsync();
            _logger.LogInformation("Issued {Count} credentials for tenant {TenantId} ({EntityType})",
                issuedCredentials.Count, tenantId, entityType);
            return issuedCredentials;
        }

        public async Task<bool> RotateCredentialAsync(string credentialId)
        {
            var credential = await _db.NationTenantCredentials.FirstOrDefaultAsync(c => c.CredentialId == credentialId);
            if (credential == null || !credential.IsActive) return false;

            credential.IsActive = false;
            credential.RevokedAt = DateTime.UtcNow;

            var newCredId = $"NCRD-{Guid.NewGuid():N}"[..32];
            var validity = credential.CredentialType == "jwt"
                ? TimeSpan.FromDays(7)
                : TimeSpan.FromDays(365);

            _db.NationTenantCredentials.Add(new NationTenantCredentialEntity
            {
                CredentialId = newCredId,
                TenantId = credential.TenantId,
                CredentialType = credential.CredentialType,
                CredentialPurpose = credential.CredentialPurpose,
                TrustRoot = credential.TrustRoot,
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.Add(validity),
                Metadata = credential.Metadata
            });

            await _db.SaveChangesAsync();
            _logger.LogInformation("Rotated credential {OldCredentialId} -> {NewCredentialId} for tenant {TenantId}",
                credentialId, newCredId, credential.TenantId);
            return true;
        }

        public async Task<bool> RevokeCredentialAsync(string credentialId, string reason)
        {
            var credential = await _db.NationTenantCredentials.FirstOrDefaultAsync(c => c.CredentialId == credentialId);
            if (credential == null || !credential.IsActive) return false;

            credential.IsActive = false;
            credential.RevokedAt = DateTime.UtcNow;

            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = credential.TenantId,
                EntityType = "credential",
                Action = "credential_revoked",
                Actor = "system",
                Resource = credentialId,
                Detail = JsonSerializer.Serialize(new { reason, credentialType = credential.CredentialType }),
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _logger.LogInformation("Revoked credential {CredentialId} for tenant {TenantId}: {Reason}",
                credentialId, credential.TenantId, reason);
            return true;
        }

        public async Task<string> IssueSovereignSigningKeyAsync(string tenantId, string trustRoot)
        {
            var credId = $"NCRD-{Guid.NewGuid():N}"[..32];
            _db.NationTenantCredentials.Add(new NationTenantCredentialEntity
            {
                CredentialId = credId,
                TenantId = tenantId,
                CredentialType = "signing_key",
                CredentialPurpose = $"sovereign_signing_{trustRoot}",
                TrustRoot = trustRoot,
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddYears(2),
                Metadata = JsonSerializer.Serialize(new
                {
                    keyType = "ECDSA",
                    curve = "P-256",
                    trustRoot,
                    purpose = trustRoot == "royal" ? "Royal CA sovereign signing" : "Government CA sovereign signing"
                })
            });

            await _db.SaveChangesAsync();
            _logger.LogInformation("Issued sovereign signing key for tenant {TenantId} with trust root {TrustRoot}", tenantId, trustRoot);
            return credId;
        }
    }
}
