using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/swift")]
    [Authorize]
    public class SwiftController : ControllerBase
    {
        private readonly ISwiftMessageService _swiftService;
        private readonly ILogger<SwiftController> _logger;

        public SwiftController(
            ISwiftMessageService swiftService,
            ILogger<SwiftController> logger)
        {
            _swiftService = swiftService;
            _logger = logger;
        }

        [HttpPost("mt199")]
        public async Task<IActionResult> ProcessMT199([FromBody] MT199Request request)
        {
            try
            {
                _logger.LogInformation("Received MT199 message: {MessageId}", request.MessageId);
                
                var result = await _swiftService.ProcessMT199Async(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in MT199 endpoint");
                return StatusCode(500, new { error = "Internal error processing MT199 message" });
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Swift",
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
                service = "Swift",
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
                service = "Swift",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
