using System;
using System.IdentityModel.Tokens.Jwt;
using System.Linq;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.IdentityModel.Tokens;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface ITenantIdentityService
    {
        Task<TenantCredentialEntity> IssueCredentialsAsync(string tenantId, string adminEmail, string adminName, string tokenDuration, bool enableMfa, bool enableDeviceTrust, string[] ipAllowlist);
        Task<TenantCredentialEntity?> GetCredentialAsync(string credentialId);
        Task<TenantCredentialEntity[]> ListCredentialsAsync(string tenantId);
        Task RevokeCredentialAsync(string credentialId, string revokedBy);
        Task<bool> ValidateCredentialAsync(string credentialId);
    }

    public class TenantIdentityService : ITenantIdentityService
    {
        private readonly FabricDbContext _db;
        private readonly IConfiguration _config;
        private readonly ILogger<TenantIdentityService> _logger;

        public TenantIdentityService(FabricDbContext db, IConfiguration config, ILogger<TenantIdentityService> logger)
        {
            _db = db;
            _config = config;
            _logger = logger;
        }

        public async Task<TenantCredentialEntity> IssueCredentialsAsync(string tenantId, string adminEmail, string adminName, string tokenDuration, bool enableMfa, bool enableDeviceTrust, string[] ipAllowlist)
        {
            var credentialId = $"CRD-{Guid.NewGuid():N}"[..32];
            var expiry = tokenDuration == "1_year" ? DateTime.UtcNow.AddYears(1) : DateTime.UtcNow.AddDays(7);

            var jwtToken = GenerateJwtToken(tenantId, adminEmail, adminName, expiry);
            var mtlsThumbprint = GenerateMtlsCertificateThumbprint();
            var lickConfig = GenerateLickConfig(tenantId);

            var jwtConfigJson = JsonSerializer.Serialize(new
            {
                tokenType = "Bearer",
                algorithm = "HS256",
                expiresAt = expiry,
                duration = tokenDuration,
                issuer = "korenet.cloud",
                audience = $"{tenantId}.korenet.cloud"
            });

            var mtlsConfigJson = JsonSerializer.Serialize(new
            {
                thumbprint = mtlsThumbprint,
                keyVault = "korenet-kv",
                algorithm = "RSA-4096",
                validFrom = DateTime.UtcNow,
                validTo = expiry
            });

            var credential = new TenantCredentialEntity
            {
                CredentialId = credentialId,
                TenantId = tenantId,
                CredentialType = "full_access",
                AdminEmail = adminEmail,
                AdminName = adminName,
                JwtConfig = jwtConfigJson,
                MtlsCertificateInfo = mtlsConfigJson,
                LickSignatureConfig = lickConfig,
                MfaEnabled = enableMfa,
                DeviceTrustEnabled = enableDeviceTrust,
                IpAllowlist = JsonSerializer.Serialize(ipAllowlist),
                Status = "active",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = expiry,
                AuditHash = ComputeAuditHash(credentialId, tenantId, adminEmail)
            };

            _db.Set<TenantCredentialEntity>().Add(credential);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Credentials issued: {CredentialId} for tenant {TenantId}, admin {Email}", credentialId, tenantId, adminEmail);
            return credential;
        }

        public async Task<TenantCredentialEntity?> GetCredentialAsync(string credentialId)
        {
            return await _db.Set<TenantCredentialEntity>().FindAsync(credentialId);
        }

        public async Task<TenantCredentialEntity[]> ListCredentialsAsync(string tenantId)
        {
            return await _db.Set<TenantCredentialEntity>()
                .Where(c => c.TenantId == tenantId && c.Status == "active")
                .OrderByDescending(c => c.IssuedAt)
                .ToArrayAsync();
        }

        public async Task RevokeCredentialAsync(string credentialId, string revokedBy)
        {
            var credential = await _db.Set<TenantCredentialEntity>().FindAsync(credentialId)
                ?? throw new InvalidOperationException($"Credential {credentialId} not found");

            credential.Status = "revoked";
            credential.RevokedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            _logger.LogInformation("Credential revoked: {CredentialId} by {Actor}", credentialId, revokedBy);
        }

        public async Task<bool> ValidateCredentialAsync(string credentialId)
        {
            var credential = await _db.Set<TenantCredentialEntity>().FindAsync(credentialId);
            if (credential == null) return false;
            if (credential.Status != "active") return false;
            if (credential.ExpiresAt.HasValue && credential.ExpiresAt.Value < DateTime.UtcNow) return false;
            return true;
        }

        private string GenerateJwtToken(string tenantId, string email, string name, DateTime expiry)
        {
            var key = _config["JwtValidation:Secret"] ?? _config["JWT_SECRET_KEY"] ?? "korenet-default-jwt-secret-key-production-77777.7.7";
            var securityKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(key));
            var credentials = new SigningCredentials(securityKey, SecurityAlgorithms.HmacSha256);

            var claims = new[]
            {
                new Claim(JwtRegisteredClaimNames.Sub, email),
                new Claim(JwtRegisteredClaimNames.Email, email),
                new Claim("name", name),
                new Claim("tenant_id", tenantId),
                new Claim("role", "tenant_admin"),
                new Claim(JwtRegisteredClaimNames.Jti, Guid.NewGuid().ToString()),
                new Claim(JwtRegisteredClaimNames.Iss, "korenet.cloud"),
                new Claim(JwtRegisteredClaimNames.Aud, $"{tenantId}.korenet.cloud")
            };

            var token = new JwtSecurityToken(
                issuer: "korenet.cloud",
                audience: $"{tenantId}.korenet.cloud",
                claims: claims,
                expires: expiry,
                signingCredentials: credentials
            );

            return new JwtSecurityTokenHandler().WriteToken(token);
        }

        private static string GenerateMtlsCertificateThumbprint()
        {
            using var rsa = RSA.Create(4096);
            var publicKey = rsa.ExportSubjectPublicKeyInfo();
            using var sha = SHA256.Create();
            var hash = sha.ComputeHash(publicKey);
            return Convert.ToHexString(hash)[..40];
        }

        private static string GenerateLickConfig(string tenantId)
        {
            using var hmac = new HMACSHA256();
            return JsonSerializer.Serialize(new
            {
                variant = "uv",
                algorithm = "HMAC-SHA256",
                keyId = $"LICK-{tenantId}",
                keyVault = "korenet-kv",
                secretName = $"lick-hmac-{tenantId}",
                headers = new[] { "x-lick-ts", "x-lick-sig", "x-lick-variant", "x-sentinel-trace", "idempotency-key" }
            });
        }

        private static string ComputeAuditHash(string credentialId, string tenantId, string email)
        {
            using var sha = SHA256.Create();
            var input = $"{credentialId}:{tenantId}:{email}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
