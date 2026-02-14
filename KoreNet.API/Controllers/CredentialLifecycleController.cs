using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/credential-lifecycle")]
    public class CredentialLifecycleController : ControllerBase
    {
        private readonly ICredentialLifecycleService _service;
        private readonly ILogger<CredentialLifecycleController> _logger;

        public CredentialLifecycleController(ICredentialLifecycleService service, ILogger<CredentialLifecycleController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("rotate")]
        public async Task<IActionResult> ScheduleRotation([FromBody] ScheduleRotationRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var entry = await _service.ScheduleRotationAsync(request.CredentialId, request.TenantId, request.RotationAt, request.InitiatedBy);
            return Ok(new { success = true, entryId = entry.EntryId, status = entry.Status, nextRotation = entry.NextRotationAt });
        }

        [HttpPost("revoke")]
        public async Task<IActionResult> RevokeCredential([FromBody] RevokeCredentialRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var entry = await _service.RevokeCredentialAsync(request.CredentialId, request.TenantId, request.Reason, request.InitiatedBy);
            return Ok(new { success = true, entryId = entry.EntryId, status = entry.Status });
        }

        [HttpPost("execute/{entryId}")]
        public async Task<IActionResult> ExecuteRotation(string entryId)
        {
            var entry = await _service.ExecuteRotationAsync(entryId);
            return Ok(new { success = true, entryId = entry.EntryId, status = entry.Status });
        }

        [HttpGet("entries")]
        public async Task<IActionResult> GetEntries([FromQuery] string tenantId, [FromQuery] string? credentialId = null)
        {
            var entries = await _service.GetLifecycleEntriesAsync(tenantId, credentialId);
            return Ok(new { entries, totalCount = entries.Length });
        }

        [HttpGet("pending")]
        public async Task<IActionResult> GetPendingRotations()
        {
            var entries = await _service.GetPendingRotationsAsync();
            return Ok(new { entries, totalCount = entries.Length });
        }

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetLifecycleDashboardAsync(tenantId);
            return Ok(dashboard);
        }
    }
}
