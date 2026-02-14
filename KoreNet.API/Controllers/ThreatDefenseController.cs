using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/threat-defense")]
    public class ThreatDefenseController : ControllerBase
    {
        private readonly IThreatDefenseService _service;
        private readonly ILogger<ThreatDefenseController> _logger;

        public ThreatDefenseController(IThreatDefenseService service, ILogger<ThreatDefenseController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("record")]
        public async Task<IActionResult> RecordThreat([FromBody] RecordThreatRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var threat = await _service.RecordThreatAsync(request.TenantId, request.ThreatType, request.Severity, request.SourceIp, request.RequestPath, request.PayloadSignature, request.Nonce, request.Details, request.Action);
            return Ok(new { success = true, threatId = threat.Id, circuitBreakerTripped = threat.CircuitBreakerTripped });
        }

        [HttpGet("threats")]
        public async Task<IActionResult> GetThreats([FromQuery] string tenantId, [FromQuery] string? threatType = null, [FromQuery] int limit = 100)
        {
            var threats = await _service.GetThreatsAsync(tenantId, threatType, limit);
            return Ok(new { threats, totalCount = threats.Length });
        }

        [HttpPost("validate-signature")]
        public async Task<IActionResult> ValidateSignature([FromBody] ValidateSignatureRequest request)
        {
            var valid = await _service.ValidatePayloadSignatureAsync(request.Payload, request.Signature, request.Timestamp);
            return Ok(new { valid });
        }

        [HttpPost("validate-nonce")]
        public async Task<IActionResult> ValidateNonce([FromBody] ValidateNonceRequest request)
        {
            var valid = await _service.ValidateNonceAsync(request.Nonce);
            return Ok(new { valid });
        }

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetThreatDashboardAsync(tenantId);
            return Ok(dashboard);
        }
    }
}
