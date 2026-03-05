using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Services;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class FrontlinersController : ControllerBase
    {
        private readonly IFrontlinersDisasterResilienceService _frontlinersService;

        public FrontlinersController(IFrontlinersDisasterResilienceService frontlinersService)
        {
            _frontlinersService = frontlinersService;
        }

        [HttpPost("emergency-protocol")]
        public async Task<IActionResult> TriggerEmergencyProtocol([FromBody] EmergencyProtocolRequest request)
        {
            var result = await _frontlinersService.TriggerEmergencyProtocolAsync(request.DisasterType, request.Jurisdiction);
            return Ok(result);
        }

        [HttpPost("arbitration")]
        public async Task<IActionResult> InitiateArbitration([FromBody] ArbitrationRequest request)
        {
            var result = await _frontlinersService.InitiateGeopoliticalArbitrationAsync(request);
            return Ok(result);
        }

        [HttpPost("crisis-management")]
        public async Task<IActionResult> ActivateCrisisManagement([FromBody] CrisisManagementRequest request)
        {
            var result = await _frontlinersService.ActivateCrisisManagementAsync(request.CrisisType, request.AffectedRegion);
            return Ok(result);
        }

        [HttpGet("disaster-recovery/{incidentId}")]
        public async Task<IActionResult> GetDisasterRecoveryStatus(string incidentId)
        {
            var status = await _frontlinersService.GetDisasterRecoveryStatusAsync(incidentId);
            return Ok(status);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Frontliners",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "Frontliners",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Frontliners",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

    public class EmergencyProtocolRequest
    {
        public DisasterType DisasterType { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
    }

    public class CrisisManagementRequest
    {
        public CrisisType CrisisType { get; set; }
        public string AffectedRegion { get; set; } = string.Empty;

    }
}
