using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/reliability")]
    public class ReliabilityController : ControllerBase
    {
        private readonly IReliabilityService _service;
        private readonly ILogger<ReliabilityController> _logger;

        public ReliabilityController(IReliabilityService service, ILogger<ReliabilityController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("events")]
        public async Task<IActionResult> RecordEvent([FromBody] RecordReliabilityEventRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var evt = await _service.RecordEventAsync(request.TenantId, request.EventType, request.ServiceName, request.ReplayData, request.CorrelationId, request.IdempotencyKey);
            return Ok(new { success = true, eventId = evt.EventId, status = evt.Status });
        }

        [HttpPost("events/{eventId}/replay")]
        public async Task<IActionResult> ReplayEvent(string eventId)
        {
            var evt = await _service.ReplayEventAsync(eventId);
            return Ok(new { success = true, eventId = evt.EventId, replayCount = evt.ReplayCount });
        }

        [HttpGet("events/{eventId}")]
        public async Task<IActionResult> GetEvent(string eventId)
        {
            var evt = await _service.GetEventAsync(eventId);
            if (evt == null) return NotFound(new { message = $"Event {eventId} not found" });
            return Ok(evt);
        }

        [HttpGet("events")]
        public async Task<IActionResult> GetEvents([FromQuery] string tenantId, [FromQuery] string? serviceName = null, [FromQuery] int limit = 100)
        {
            var events = await _service.GetEventsAsync(tenantId, serviceName, limit);
            return Ok(new { events, totalCount = events.Length });
        }

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetReliabilityDashboardAsync(tenantId);
            return Ok(dashboard);
        }
    }
}
