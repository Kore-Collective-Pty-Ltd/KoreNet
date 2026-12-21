using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface ITenantProvisioningService
    {
        Task<TenantProvisionEntity> ProvisionTenantAsync(string applicationId, string institutionName, string bankSlug, string provisionedBy);
        Task<TenantProvisionEntity?> GetTenantAsync(string tenantId);
        Task<TenantProvisionEntity?> GetTenantByApplicationAsync(string applicationId);
        Task<TenantProvisionEntity[]> ListTenantsAsync(string? status = null);
        Task<TenantProvisionEntity> ActivateTenantAsync(string tenantId, string activatedBy);
        Task<TenantProvisionEntity> UpdateTenantStatusAsync(string tenantId, string status, string updatedBy);
    }

    public class TenantProvisioningService : ITenantProvisioningService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<TenantProvisioningService> _logger;

        public TenantProvisioningService(FabricDbContext db, ILogger<TenantProvisioningService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<TenantProvisionEntity> ProvisionTenantAsync(string applicationId, string institutionName, string bankSlug, string provisionedBy)
        {
            var existing = await GetTenantByApplicationAsync(applicationId);
            if (existing != null)
            {
                _logger.LogInformation(
                    "Tenant already provisioned for application {ApplicationId}: {TenantId}",
                    applicationId,
                    existing.TenantId);
                return existing;
            }

            var slug = bankSlug.ToLowerInvariant().Replace(" ", "-");
            var tenantId = $"TNT-{Guid.NewGuid():N}"[..32];
            var primaryDomain = $"{slug}.korenet.cloud";
            var adminDomain = $"{slug}admin.korenet.cloud";

            var directoryListing = JsonSerializer.Serialize(new
            {
                institutionName,
                operatorEmail = provisionedBy,
                slug,
                primaryDomain,
                adminDomain,
                registeredAt = DateTime.UtcNow,
                status = "active",
                visibility = "public"
            });

            var onboardingPortals = JsonSerializer.Serialize(new
            {
                bankPortal = $"https://{primaryDomain}",
                adminPortal = $"https://{adminDomain}",
                apiEndpoint = $"https://{primaryDomain}/api",
                statusPage = $"https://{primaryDomain}/status",
                documentationUrl = $"https://{primaryDomain}/docs"
            });

            var dnsRecords = JsonSerializer.Serialize(new[]
            {
                new { type = "CNAME", name = slug, value = "akskoreneet.korenet.cloud", ttl = 300 },
                new { type = "CNAME", name = $"{slug}admin", value = "akskoreneet.korenet.cloud", ttl = 300 },
                new { type = "TXT", name = $"_dmarc.{slug}", value = "v=DMARC1; p=reject", ttl = 3600 }
            });

            var tlsCertificates = JsonSerializer.Serialize(new
            {
                primaryCert = "wildcardcloudcert",
                adminCert = "wildcardcloudcert",
                keyVault = "korenet-kv",
                autoRenew = true
            });

            var ingressConfig = JsonSerializer.Serialize(new
            {
                className = "nginx",
                annotations = new
                {
                    sslRedirect = true,
                    forceSSL = true,
                    backendProtocol = "HTTP",
                    proxyBodySize = "50m",
                    enableModSecurity = true
                },
                tls = new { secretName = "korenetcloud" }
            });

            var tenant = new TenantProvisionEntity
            {
                TenantId = tenantId,
                ApplicationId = applicationId,
                InstitutionName = institutionName,
                BankSlug = slug,
                PrimaryDomain = primaryDomain,
                AdminDomain = adminDomain,
                Status = "provisioning",
                DirectoryListing = directoryListing,
                OnboardingPortals = onboardingPortals,
                DnsRecords = dnsRecords,
                TlsCertificates = tlsCertificates,
                IngressConfig = ingressConfig,
                ProvisionedBy = provisionedBy,
                AuditHash = ComputeAuditHash(tenantId, applicationId, slug)
            };

            _db.Set<TenantProvisionEntity>().Add(tenant);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Tenant provisioned: {TenantId} for {Institution} at {Domain}", tenantId, institutionName, primaryDomain);
            return tenant;
        }

        public async Task<TenantProvisionEntity?> GetTenantAsync(string tenantId)
        {
            return await _db.Set<TenantProvisionEntity>().FindAsync(tenantId);
        }

        public async Task<TenantProvisionEntity?> GetTenantByApplicationAsync(string applicationId)
        {
            return await _db.Set<TenantProvisionEntity>().FirstOrDefaultAsync(t => t.ApplicationId == applicationId);
        }

        public async Task<TenantProvisionEntity[]> ListTenantsAsync(string? status = null)
        {
            var query = _db.Set<TenantProvisionEntity>().AsQueryable();
            if (!string.IsNullOrEmpty(status))
                query = query.Where(t => t.Status == status);
            return await query.OrderByDescending(t => t.CreatedAt).ToArrayAsync();
        }

        public async Task<TenantProvisionEntity> ActivateTenantAsync(string tenantId, string activatedBy)
        {
            var tenant = await _db.Set<TenantProvisionEntity>().FindAsync(tenantId)
                ?? throw new InvalidOperationException($"Tenant {tenantId} not found");

            tenant.Status = "active";
            tenant.ActivatedAt = DateTime.UtcNow;
            tenant.UpdatedAt = DateTime.UtcNow;
            tenant.AuditHash = ComputeAuditHash(tenantId, tenant.ApplicationId, tenant.BankSlug);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Tenant activated: {TenantId} by {Actor}", tenantId, activatedBy);
            return tenant;
        }

        public async Task<TenantProvisionEntity> UpdateTenantStatusAsync(string tenantId, string status, string updatedBy)
        {
            var tenant = await _db.Set<TenantProvisionEntity>().FindAsync(tenantId)
                ?? throw new InvalidOperationException($"Tenant {tenantId} not found");

            tenant.Status = status;
            tenant.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();
            return tenant;
        }

        private static string ComputeAuditHash(string tenantId, string applicationId, string slug)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{tenantId}:{applicationId}:{slug}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
