using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class UllController : ControllerBase
    {
        private readonly ILogger<UllController> _logger;
        private readonly IUllBroadcastOrchestrator _ullBroadcastOrchestrator;

        public UllController(ILogger<UllController> logger, IUllBroadcastOrchestrator ullBroadcastOrchestrator)
        {
            _logger = logger;
            _ullBroadcastOrchestrator = ullBroadcastOrchestrator;
        }

        [HttpPost("broadcast")]
        [AllowAnonymous]
        public async Task<IActionResult> Broadcast([FromBody] UllBroadcastRequest request, CancellationToken ct = default)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    return BadRequest(new
                    {
                        success = false,
                        error = "KoreId is required"
                    });
                }

                _logger.LogInformation("Broadcasting to ULL: {KoreId}", request.KoreId);

                var result = await _ullBroadcastOrchestrator.BroadcastAsync(request, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting to ULL");
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }
    
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Ull",
                status = "HEALTHY",
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "Ull",
                ready = true,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Ull",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}
}
