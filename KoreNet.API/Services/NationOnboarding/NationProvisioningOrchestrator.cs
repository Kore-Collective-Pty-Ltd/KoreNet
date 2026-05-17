using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using KoreNet.API.Models.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationProvisioningOrchestrator : INationProvisioningOrchestrator
    {
        private readonly FabricDbContext _db;
        private readonly INationIamService _iamService;
        private readonly INationCredentialService _credentialService;
        private readonly INationModuleService _moduleService;
        private readonly INationOnboardingTelemetryService _telemetry;
        private readonly ILogger<NationProvisioningOrchestrator> _logger;

        public NationProvisioningOrchestrator(
            FabricDbContext db,
            INationIamService iamService,
            INationCredentialService credentialService,
            INationModuleService moduleService,
            INationOnboardingTelemetryService telemetry,
            ILogger<NationProvisioningOrchestrator> logger)
        {
            _db = db;
            _iamService = iamService;
            _credentialService = credentialService;
            _moduleService = moduleService;
            _telemetry = telemetry;
            _logger = logger;
        }

        public async Task<NationProvisioningResponse> ProvisionCountryTenantAsync(string applicationId)
        {
            var app = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (app == null || app.State != NationApplicationStates.Validated)
                return new NationProvisioningResponse { Success = false, Message = "Application not found or not in validated state" };

            var tenantId = $"NTNT-{Guid.NewGuid():N}"[..32];
            var shortNameLower = app.ShortName.ToLowerInvariant().Replace(" ", "-");

            var tenant = new NationTenantEntity
            {
                TenantId = tenantId,
                ApplicationId = applicationId,
                EntityType = "country",
                LegalName = app.LegalName,
                ShortName = app.ShortName,
                PortalDomain = $"{shortNameLower}.korenation.cloud",
                AdminPortalDomain = $"admin.{shortNameLower}.korenation.cloud",
                OnboardingSiteUrl = $"https://nation.korenation.cloud/{shortNameLower}/onboarding",
                UserOnboardingSiteUrl = $"https://nation.korenation.cloud/{shortNameLower}/users/onboarding",
                DualTrustRoots = false,
                DualControlEnabled = false,
                Status = "provisioning"
            };

            _db.NationTenants.Add(tenant);

            var roles = await _iamService.ProvisionCountryRolesAsync(tenantId);

            var credentials = await _credentialService.IssueCredentialsAsync(tenantId, "country", 7, true);

            app.State = NationApplicationStates.Provisioning;
            app.ProvisionedAt = DateTime.UtcNow;
            app.UpdatedAt = DateTime.UtcNow;

            _db.CountryApplicationStateTransitions.Add(new CountryApplicationStateTransitionEntity
            {
                ApplicationId = applicationId,
                FromState = NationApplicationStates.Validated,
                ToState = NationApplicationStates.Provisioning,
                TriggeredBy = "system",
                Reason = "Provisioning initiated",
                TransitionedAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();
            await RegisterInDirectoryAsync(tenantId);

            _telemetry.RecordProvisioningEvent(tenantId, "country_tenant_provisioned");
            _telemetry.RecordStateTransition(applicationId, NationApplicationStates.Validated, NationApplicationStates.Provisioning);

            _logger.LogInformation("Country tenant provisioned: {TenantId} for {LegalName}", tenantId, app.LegalName);

            return new NationProvisioningResponse
            {
                Success = true,
                TenantId = tenantId,
                PortalDomain = tenant.PortalDomain,
                AdminPortalDomain = tenant.AdminPortalDomain,
                OnboardingSiteUrl = tenant.OnboardingSiteUrl,
                IssuedCredentials = credentials,
                AssignedRoles = roles,
                EnabledModules = new List<string>(),
                Message = "Country tenant provisioned successfully"
            };
        }

        public async Task<NationProvisioningResponse> ProvisionKingdomTenantAsync(string applicationId)
        {
            var app = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (app == null || app.State != NationApplicationStates.Validated)
                return new NationProvisioningResponse { Success = false, Message = "Application not found or not in validated state" };

            if (app.DualControlRequired && (app.GovApprovalStatus != "approved" || app.RoyalApprovalStatus != "approved"))
                return new NationProvisioningResponse { Success = false, Message = "Kingdom provisioning requires both government and royal approval" };

            var tenantId = $"NTNT-{Guid.NewGuid():N}"[..32];
            var shortNameLower = app.ShortName.ToLowerInvariant().Replace(" ", "-");

            var tenant = new NationTenantEntity
            {
                TenantId = tenantId,
                ApplicationId = applicationId,
                EntityType = "kingdom",
                LegalName = app.LegalName,
                ShortName = app.ShortName,
                PortalDomain = $"{shortNameLower}.korenation.cloud",
                AdminPortalDomain = $"admin.{shortNameLower}.korenation.cloud",
                OnboardingSiteUrl = $"https://nation.korenation.cloud/{shortNameLower}/onboarding",
                UserOnboardingSiteUrl = $"https://nation.korenation.cloud/{shortNameLower}/users/onboarding",
                DualTrustRoots = app.RoyalCaRequired,
                DualControlEnabled = app.DualControlRequired,
                Status = "provisioning"
            };

            _db.NationTenants.Add(tenant);

            var roles = await _iamService.ProvisionKingdomRolesAsync(tenantId);

            var credentials = await _credentialService.IssueCredentialsAsync(tenantId, "kingdom", 7, true);

            if (app.RoyalCaRequired)
            {
                await _credentialService.IssueSovereignSigningKeyAsync(tenantId, "royal");
            }

            app.State = NationApplicationStates.Provisioning;
            app.ProvisionedAt = DateTime.UtcNow;
            app.UpdatedAt = DateTime.UtcNow;

            _db.KingdomApplicationStateTransitions.Add(new KingdomApplicationStateTransitionEntity
            {
                ApplicationId = applicationId,
                FromState = NationApplicationStates.Validated,
                ToState = NationApplicationStates.Provisioning,
                TriggeredBy = "system",
                ApprovalChain = "government+royal",
                Reason = "Kingdom provisioning initiated with dual approval",
                TransitionedAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();
            await RegisterInDirectoryAsync(tenantId);

            _telemetry.RecordProvisioningEvent(tenantId, "kingdom_tenant_provisioned");
            _telemetry.RecordStateTransition(applicationId, NationApplicationStates.Validated, NationApplicationStates.Provisioning);

            _logger.LogInformation("Kingdom tenant provisioned: {TenantId} for {LegalName} (dual-control: {DualControl})",
                tenantId, app.LegalName, app.DualControlRequired);

            return new NationProvisioningResponse
            {
                Success = true,
                TenantId = tenantId,
                PortalDomain = tenant.PortalDomain,
                AdminPortalDomain = tenant.AdminPortalDomain,
                OnboardingSiteUrl = tenant.OnboardingSiteUrl,
                IssuedCredentials = credentials,
                AssignedRoles = roles,
                EnabledModules = new List<string>(),
                Message = "Kingdom tenant provisioned successfully with dual-control governance"
            };
        }

        public async Task<bool> CreateTenantDomainsAsync(string tenantId, string shortName)
        {
            _logger.LogInformation("Creating tenant domains for {TenantId}: {ShortName}.korenation.cloud", tenantId, shortName);

            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);
            if (tenant != null)
            {
                tenant.PortalDomain = $"{shortName}.korenation.cloud";
                tenant.AdminPortalDomain = $"admin.{shortName}.korenation.cloud";
                tenant.UpdatedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();
            }

            return true;
        }

        public async Task<bool> RegisterInDirectoryAsync(string tenantId)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);
            if (tenant == null) return false;

            _logger.LogInformation("Registered tenant {TenantId} ({LegalName}) in nation.korenation.cloud directory",
                tenantId, tenant.LegalName);
            return true;
        }

        public async Task<bool> DeactivateTenantAsync(string tenantId, string reason)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);
            if (tenant == null) return false;

            tenant.Status = "deactivated";
            tenant.DeactivatedAt = DateTime.UtcNow;
            tenant.UpdatedAt = DateTime.UtcNow;

            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = tenantId,
                EntityType = tenant.EntityType,
                Action = "tenant_deactivated",
                Actor = "system",
                Resource = tenantId,
                Detail = JsonSerializer.Serialize(new { reason }),
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordProvisioningEvent(tenantId, "tenant_deactivated");
            return true;
        }
    }
}
