using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class HealthController : ControllerBase
    {
        private readonly ILogger<HealthController> _logger;
        private readonly ISovereignOnboardingService _onboardingService;

        public HealthController(
            ILogger<HealthController> logger,
            ISovereignOnboardingService onboardingService)
        {
            _logger = logger;
            _onboardingService = onboardingService;
        }

        [HttpGet]
        [AllowAnonymous]
        public async Task<ActionResult<HeartbeatResponse>> GetHealth([FromQuery] string? sovereignId = null)
        {
            sovereignId ??= "system";
            _logger.LogInformation("Health check request for sovereign: {SovereignId}", sovereignId);

            try
            {
                var response = await _onboardingService.GetHeartbeatAsync(sovereignId);
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in health check for sovereign: {SovereignId}", sovereignId);
                return StatusCode(500, new { status = "Error", message = ex.Message, timestamp = DateTime.UtcNow });
            }
        }

        [HttpGet("heartbeat")]
        [AllowAnonymous]
        public IActionResult GetHeartbeat()
        {
            return Ok(new { status = "OK", module = "LICKSovereign", version = "77777.7.7", timestamp = DateTime.UtcNow });
        }
    }
}
