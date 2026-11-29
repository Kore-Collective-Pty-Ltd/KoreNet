using System;
using System.Threading.Tasks;
using Fabric.Data.Data;
using KoreNet.API.Models.NationOnboarding;
using KoreNet.API.Services.NationOnboarding;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers.NationOnboarding
{
    [ApiController]
    [Route("api/nation/provisioning")]
    public class NationProvisioningController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly INationProvisioningOrchestrator _provisioningOrchestrator;
        private readonly INationIamService _iamService;
        private readonly INationCredentialService _credentialService;
        private readonly INationModuleService _moduleService;
        private readonly INationReportingService _reportingService;
        private readonly INationWorkflowOrchestrator _workflowOrchestrator;
        private readonly INationSovereignPolicyEngine _policyEngine;
        private readonly INationOnboardingTelemetryService _telemetry;
        private readonly ILogger<NationProvisioningController> _logger;

        public NationProvisioningController(
            FabricDbContext db,
            INationProvisioningOrchestrator provisioningOrchestrator,
            INationIamService iamService,
            INationCredentialService credentialService,
            INationModuleService moduleService,
            INationReportingService reportingService,
            INationWorkflowOrchestrator workflowOrchestrator,
            INationSovereignPolicyEngine policyEngine,
            INationOnboardingTelemetryService telemetry,
            ILogger<NationProvisioningController> logger)
        {
            _db = db;
            _provisioningOrchestrator = provisioningOrchestrator;
            _iamService = iamService;
            _credentialService = credentialService;
            _moduleService = moduleService;
            _reportingService = reportingService;
            _workflowOrchestrator = workflowOrchestrator;
            _policyEngine = policyEngine;
            _telemetry = telemetry;
            _logger = logger;
        }

        /// <summary>
        /// Provision Tenant.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("provision")]
        public async Task<IActionResult> ProvisionTenant([FromBody] NationProvisioningRequest request)
        {
            if (!ModelState.IsValid)
                return BadRequest(new NationProvisioningResponse { Success = false, Message = "Invalid request" });

            NationProvisioningResponse result;
            if (request.EntityType == "country")
                result = await _provisioningOrchestrator.ProvisionCountryTenantAsync(request.ApplicationId);
            else if (request.EntityType == "kingdom")
                result = await _provisioningOrchestrator.ProvisionKingdomTenantAsync(request.ApplicationId);
            else
                return BadRequest(new NationProvisioningResponse { Success = false, Message = "Invalid entity type" });

            if (!result.Success)
                return BadRequest(result);

            if (request.EnabledModules.Count > 0)
            {
                foreach (var moduleName in request.EnabledModules)
                {
                    await _moduleService.EnableModuleAsync(result.TenantId, moduleName);
                    result.EnabledModules.Add(moduleName);
                }
            }

            return Ok(result);
        }

        /// <summary>
        /// Activate Tenant.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("activate/{applicationId}")]
        public async Task<IActionResult> ActivateTenant(string applicationId, [FromQuery] string entityType = "country")
        {
            var success = await _workflowOrchestrator.ExecuteActivationWorkflowAsync(applicationId, entityType);
            if (!success)
                return BadRequest(new { success = false, message = "Activation failed" });

            return Ok(new { success = true, message = "Tenant activated successfully" });
        }

        /// <summary>
        /// Deactivate Tenant.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("deactivate/{tenantId}")]
        public async Task<IActionResult> DeactivateTenant(string tenantId, [FromQuery] string reason = "Administrative action")
        {
            var success = await _provisioningOrchestrator.DeactivateTenantAsync(tenantId, reason);
            if (!success)
                return BadRequest(new { success = false, message = "Deactivation failed" });

            return Ok(new { success = true, message = "Tenant deactivated" });
        }

        /// <summary>
        /// Get Tenant.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("tenant/{tenantId}")]
        public async Task<IActionResult> GetTenant(string tenantId)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);
            if (tenant == null) return NotFound();
            return Ok(tenant);
        }

        /// <summary>
        /// List Tenants.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("tenants")]
        public async Task<IActionResult> ListTenants([FromQuery] string? entityType = null, [FromQuery] string? status = null)
        {
            var query = _db.NationTenants.AsQueryable();
            if (!string.IsNullOrEmpty(entityType))
                query = query.Where(t => t.EntityType == entityType);
            if (!string.IsNullOrEmpty(status))
                query = query.Where(t => t.Status == status);

            var tenants = await query.OrderByDescending(t => t.CreatedAt).ToListAsync();
            return Ok(tenants);
        }

        /// <summary>
        /// Toggle Module.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("module/toggle")]
        public async Task<IActionResult> ToggleModule([FromBody] NationModuleToggleRequest request)
        {
            if (!ModelState.IsValid)
                return BadRequest(new { success = false, message = "Invalid request" });

            bool success;
            switch (request.Action)
            {
                case "enable":
                    success = await _moduleService.EnableModuleAsync(request.TenantId, request.ModuleName);
                    break;
                case "disable":
                    success = await _moduleService.DisableModuleAsync(request.TenantId, request.ModuleName);
                    break;
                case "kill_switch":
                    success = await _moduleService.ActivateKillSwitchAsync(request.TenantId, request.ModuleName);
                    break;
                case "rollback":
                    success = await _moduleService.RollbackModuleAsync(request.TenantId, request.ModuleName);
                    break;
                default:
                    return BadRequest(new { success = false, message = "Invalid action" });
            }

            return Ok(new { success, message = $"Module {request.Action} {(success ? "successful" : "failed")}" });
        }

        /// <summary>
        /// Get Available Modules.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("modules")]
        public async Task<IActionResult> GetAvailableModules()
        {
            var modules = await _moduleService.GetAvailableModulesAsync();
            return Ok(new { modules });
        }

        /// <summary>
        /// Get Tenant Modules.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("modules/{tenantId}")]
        public async Task<IActionResult> GetTenantModules(string tenantId)
        {
            var modules = await _db.NationTenantModules
                .Where(m => m.TenantId == tenantId)
                .ToListAsync();
            return Ok(modules);
        }

        /// <summary>
        /// Rotate Credential.
        /// </summary>
        /// <param name="credentialId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("credential/rotate/{credentialId}")]
        public async Task<IActionResult> RotateCredential(string credentialId)
        {
            var success = await _credentialService.RotateCredentialAsync(credentialId);
            return Ok(new { success, message = success ? "Credential rotated" : "Rotation failed" });
        }

        /// <summary>
        /// Revoke Credential.
        /// </summary>
        /// <param name="credentialId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("credential/revoke/{credentialId}")]
        public async Task<IActionResult> RevokeCredential(string credentialId, [FromQuery] string reason = "Administrative revocation")
        {
            var success = await _credentialService.RevokeCredentialAsync(credentialId, reason);
            return Ok(new { success, message = success ? "Credential revoked" : "Revocation failed" });
        }

        /// <summary>
        /// Get Tenant Credentials.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("credentials/{tenantId}")]
        public async Task<IActionResult> GetTenantCredentials(string tenantId)
        {
            var credentials = await _db.NationTenantCredentials
                .Where(c => c.TenantId == tenantId)
                .ToListAsync();
            return Ok(credentials);
        }

        /// <summary>
        /// Get Tenant Roles.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("roles/{tenantId}")]
        public async Task<IActionResult> GetTenantRoles(string tenantId)
        {
            var roles = await _db.NationTenantRoles
                .Where(r => r.TenantId == tenantId)
                .ToListAsync();
            return Ok(roles);
        }

        /// <summary>
        /// Create Report Subscription.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("report/subscribe")]
        public async Task<IActionResult> CreateReportSubscription([FromBody] NationReportSubscriptionRequest request)
        {
            var subscriptionId = await _reportingService.CreateSubscriptionAsync(request);
            return Ok(new { success = true, subscriptionId });
        }

        /// <summary>
        /// Cancel Report Subscription.
        /// </summary>
        /// <param name="subscriptionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpDelete("report/subscription/{subscriptionId}")]
        public async Task<IActionResult> CancelReportSubscription(string subscriptionId)
        {
            var success = await _reportingService.CancelSubscriptionAsync(subscriptionId);
            return Ok(new { success });
        }

        /// <summary>
        /// Get Compliance Report.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("report/compliance/{tenantId}")]
        public async Task<IActionResult> GetComplianceReport(string tenantId, [FromQuery] string reportType = "full")
        {
            var report = await _reportingService.GenerateComplianceReportAsync(tenantId, reportType);
            return Ok(report);
        }

        /// <summary>
        /// Get Monitoring Status.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("monitoring/{tenantId}")]
        public async Task<IActionResult> GetMonitoringStatus(string tenantId)
        {
            var status = await _reportingService.GetMonitoringStatusAsync(tenantId);
            return Ok(status);
        }

        /// <summary>
        /// Get Ssp Status.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("ssp/{tenantId}")]
        public async Task<IActionResult> GetSspStatus(string tenantId)
        {
            var status = await _reportingService.GetSspStatusAsync(tenantId);
            return Ok(status);
        }

        /// <summary>
        /// Get Sgcp Status.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("sgcp/{tenantId}")]
        public async Task<IActionResult> GetSgcpStatus(string tenantId)
        {
            var status = await _reportingService.GetSgcpStatusAsync(tenantId);
            return Ok(status);
        }

        /// <summary>
        /// Get Sovereign Audit Log.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("audit/sovereign/{tenantId}")]
        public async Task<IActionResult> GetSovereignAuditLog(string tenantId, [FromQuery] int page = 1, [FromQuery] int pageSize = 50)
        {
            var logs = await _db.NationSovereignAuditLog
                .Where(l => l.TenantId == tenantId)
                .OrderByDescending(l => l.OccurredAt)
                .Skip((page - 1) * pageSize)
                .Take(pageSize)
                .ToListAsync();
            return Ok(logs);
        }

        /// <summary>
        /// Validate Dual Control.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <param name="action">The action parameter.</param>
        /// <param name="governmentApprover">The governmentApprover parameter.</param>
        /// <param name="royalApprover">The royalApprover parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("dual-control/validate")]
        public async Task<IActionResult> ValidateDualControl(
            [FromQuery] string tenantId,
            [FromQuery] string action,
            [FromQuery] string governmentApprover,
            [FromQuery] string royalApprover)
        {
            var success = await _policyEngine.EnforceDualControlAsync(tenantId, action, governmentApprover, royalApprover);
            return Ok(new { success, message = success ? "Dual control validated" : "Dual control validation failed" });
        }

        /// <summary>
        /// Get Nation Directory.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("directory")]
        public async Task<IActionResult> GetNationDirectory()
        {
            var tenants = await _db.NationTenants
                .Where(t => t.Status == "active")
                .Select(t => new
                {
                    t.TenantId, t.LegalName, t.ShortName, t.EntityType,
                    t.PortalDomain, t.AdminPortalDomain, t.ActivatedAt
                })
                .ToListAsync();
            return Ok(new { count = tenants.Count, nations = tenants });
        }
    }
}
