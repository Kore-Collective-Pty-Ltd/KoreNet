using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/tenants")]
    public class TenantProvisioningController : ControllerBase
    {
        private readonly ITenantProvisioningService _tenantService;
        private readonly ILogger<TenantProvisioningController> _logger;

        public TenantProvisioningController(ITenantProvisioningService tenantService, ILogger<TenantProvisioningController> logger)
        {
            _tenantService = tenantService;
            _logger = logger;
        }

        [HttpPost("provision")]
        public async Task<IActionResult> ProvisionTenant([FromBody] TenantProvisionRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var tenant = await _tenantService.ProvisionTenantAsync(
                request.ApplicationId,
                request.BankSlug,
                request.BankSlug,
                "system"
            );

            return Ok(new TenantProvisionResponse
            {
                Success = true,
                TenantId = tenant.TenantId,
                PrimaryDomain = tenant.PrimaryDomain,
                AdminDomain = tenant.AdminDomain,
                Status = tenant.Status,
                Message = $"Tenant provisioned: {tenant.PrimaryDomain}"
            });
        }

        [HttpGet("{tenantId}")]
        public async Task<IActionResult> GetTenant(string tenantId)
        {
            var tenant = await _tenantService.GetTenantAsync(tenantId);
            if (tenant == null) return NotFound(new { message = $"Tenant {tenantId} not found" });

            return Ok(new TenantDetailResponse
            {
                TenantId = tenant.TenantId,
                ApplicationId = tenant.ApplicationId,
                InstitutionName = tenant.InstitutionName,
                BankSlug = tenant.BankSlug,
                PrimaryDomain = tenant.PrimaryDomain,
                AdminDomain = tenant.AdminDomain,
                Status = tenant.Status,
                DirectoryListing = tenant.DirectoryListing,
                OnboardingPortals = tenant.OnboardingPortals,
                CreatedAt = tenant.CreatedAt,
                ActivatedAt = tenant.ActivatedAt
            });
        }

        [HttpGet]
        public async Task<IActionResult> ListTenants([FromQuery] string? status = null)
        {
            var tenants = await _tenantService.ListTenantsAsync(status);
            return Ok(new TenantListResponse
            {
                Tenants = tenants.Select(t => new TenantDetailResponse
                {
                    TenantId = t.TenantId,
                    ApplicationId = t.ApplicationId,
                    InstitutionName = t.InstitutionName,
                    BankSlug = t.BankSlug,
                    PrimaryDomain = t.PrimaryDomain,
                    AdminDomain = t.AdminDomain,
                    Status = t.Status,
                    CreatedAt = t.CreatedAt,
                    ActivatedAt = t.ActivatedAt
                }).ToArray(),
                TotalCount = tenants.Length
            });
        }

        [HttpPost("{tenantId}/activate")]
        public async Task<IActionResult> ActivateTenant(string tenantId)
        {
            var tenant = await _tenantService.ActivateTenantAsync(tenantId, "admin");
            return Ok(new TenantProvisionResponse
            {
                Success = true,
                TenantId = tenant.TenantId,
                PrimaryDomain = tenant.PrimaryDomain,
                AdminDomain = tenant.AdminDomain,
                Status = tenant.Status,
                Message = "Tenant activated"
            });
        }
    }
}
