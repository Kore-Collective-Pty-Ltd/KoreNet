using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/compliance")]
    public class CompliancePolicyController : ControllerBase
    {
        private readonly ICompliancePolicyService _service;
        private readonly ILogger<CompliancePolicyController> _logger;

        public CompliancePolicyController(ICompliancePolicyService service, ILogger<CompliancePolicyController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("policies")]
        public async Task<IActionResult> CreatePolicy([FromBody] CreateCompliancePolicyRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var policy = await _service.CreatePolicyAsync(request.TenantId, request.Framework, request.ControlId, request.ControlName, request.Description);
            return Ok(new { success = true, policyId = policy.PolicyId, framework = policy.Framework });
        }

        [HttpGet("policies/{policyId}")]
        public async Task<IActionResult> GetPolicy(string policyId)
        {
            var policy = await _service.GetPolicyAsync(policyId);
            if (policy == null) return NotFound(new { message = $"Policy {policyId} not found" });
            return Ok(policy);
        }

        [HttpGet("policies")]
        public async Task<IActionResult> ListPolicies([FromQuery] string tenantId, [FromQuery] string? framework = null, [FromQuery] string? status = null)
        {
            var policies = await _service.ListPoliciesAsync(tenantId, framework, status);
            return Ok(new { policies, totalCount = policies.Length });
        }

        [HttpPost("policies/{policyId}/assess")]
        public async Task<IActionResult> AssessPolicy(string policyId, [FromBody] AssessCompliancePolicyRequest request)
        {
            var policy = await _service.AssessPolicyAsync(policyId, request.Status, request.Evidence, request.Assessor);
            return Ok(new { success = true, policyId = policy.PolicyId, status = policy.Status });
        }

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetComplianceDashboardAsync(tenantId);
            return Ok(dashboard);
        }

        [HttpGet("mapping")]
        public async Task<IActionResult> GetMapping([FromQuery] string tenantId)
        {
            var mapping = await _service.GetComplianceMappingAsync(tenantId);
            return Ok(mapping);
        }
    }
}
