using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/governance")]
    public class GovernanceAuditController : ControllerBase
    {
        private readonly IGovernanceAuditService _service;
        private readonly ILogger<GovernanceAuditController> _logger;

        public GovernanceAuditController(IGovernanceAuditService service, ILogger<GovernanceAuditController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("logs")]
        public async Task<IActionResult> LogEvent([FromBody] GovernanceLogRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var log = await _service.LogEventAsync(request.TenantId, request.Category, request.EventType, request.Actor, request.ResourceType, request.ResourceId, request.EventData, request.PreviousState, request.NewState, request.IpAddress, request.UserAgent);
            return Ok(new { success = true, logId = log.Id, integrityHash = log.IntegrityHash });
        }

        [HttpGet("logs")]
        public async Task<IActionResult> QueryLogs([FromQuery] string tenantId, [FromQuery] string? category = null, [FromQuery] string? resourceType = null, [FromQuery] DateTime? from = null, [FromQuery] DateTime? to = null, [FromQuery] int limit = 100)
        {
            var logs = await _service.QueryLogsAsync(tenantId, category, resourceType, from, to, limit);
            return Ok(new { logs, totalCount = logs.Length });
        }

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetGovernanceDashboardAsync(tenantId);
            return Ok(dashboard);
        }

        [HttpPost("verify-integrity")]
        public async Task<IActionResult> VerifyIntegrity([FromBody] VerifyIntegrityRequest request)
        {
            var valid = await _service.VerifyIntegrityAsync(request.TenantId, request.FromId, request.ToId);
            return Ok(new { valid, tenantId = request.TenantId });
        }
    }
}
