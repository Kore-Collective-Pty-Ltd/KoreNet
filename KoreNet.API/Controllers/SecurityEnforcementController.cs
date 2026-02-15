using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/security-enforcement")]
    public class SecurityEnforcementController : ControllerBase
    {
        private readonly ISecurityEnforcementService _service;
        private readonly ILogger<SecurityEnforcementController> _logger;

        public SecurityEnforcementController(ISecurityEnforcementService service, ILogger<SecurityEnforcementController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("policies")]
        public async Task<IActionResult> CreatePolicy([FromBody] CreateZeroTrustPolicyRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var policy = await _service.CreatePolicyAsync(request.TenantId, request.PolicyName, request.PolicyType, request.Rules);
            return Ok(new { success = true, policyId = policy.PolicyId, status = policy.Status });
        }

        [HttpGet("policies/{policyId}")]
        public async Task<IActionResult> GetPolicy(string policyId)
        {
            var policy = await _service.GetPolicyAsync(policyId);
            if (policy == null) return NotFound(new { message = $"Policy {policyId} not found" });
            return Ok(policy);
        }

        [HttpGet("policies")]
        public async Task<IActionResult> ListPolicies([FromQuery] string tenantId, [FromQuery] string? status = null)
        {
            var policies = await _service.ListPoliciesAsync(tenantId, status);
            return Ok(new { policies, totalCount = policies.Length });
        }

        [HttpPut("policies/{policyId}")]
        public async Task<IActionResult> UpdatePolicy(string policyId, [FromBody] UpdatePolicyRequest request)
        {
            var policy = await _service.UpdatePolicyAsync(policyId, request.Rules, "system");
            return Ok(new { success = true, policyId = policy.PolicyId, version = policy.Version });
        }

        [HttpPost("events")]
        public async Task<IActionResult> RecordEvent([FromBody] RecordSecurityEventRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var evt = await _service.RecordSecurityEventAsync(request.TenantId, request.EventType, request.Severity, request.ActorId, request.SourceIp, request.DeviceFingerprint, request.GeoLocation, request.EventData);
            return Ok(new { success = true, eventId = evt.Id });
        }

        [HttpGet("events")]
        public async Task<IActionResult> GetEvents([FromQuery] string tenantId, [FromQuery] string? severity = null, [FromQuery] int limit = 100)
        {
            var events = await _service.GetSecurityEventsAsync(tenantId, severity, limit);
            return Ok(new { events, totalCount = events.Length });
        }

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetSecurityDashboardAsync(tenantId);
            return Ok(dashboard);
        }
    }
}
