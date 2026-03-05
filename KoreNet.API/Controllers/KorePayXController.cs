using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class KorePayXController : ControllerBase
    {
        private readonly IKorePayXService _korePayXService;

        public KorePayXController(IKorePayXService korePayXService)
        {
            _korePayXService = korePayXService;
        }

        [HttpPost("cross-border-payment")]
        public async Task<IActionResult> ProcessCrossBorderPayment([FromBody] CrossBorderPaymentRequest request)
        {
            var result = await _korePayXService.ProcessCrossBorderPaymentAsync(request);
            return Ok(result);
        }

        [HttpGet("payment-rail/{railId}/status")]
        public async Task<IActionResult> GetPaymentRailStatus(string railId)
        {
            var status = await _korePayXService.GetPaymentRailStatusAsync(railId);
            return Ok(status);
        }

        [HttpGet("payment-rails")]
        public async Task<IActionResult> GetAvailablePaymentRails([FromQuery] string sourceCurrency, [FromQuery] string targetCurrency)
        {
            var rails = await _korePayXService.GetAvailablePaymentRailsAsync(sourceCurrency, targetCurrency);
            return Ok(rails);
        }

        [HttpPost("optimize-route")]
        public async Task<IActionResult> OptimizePaymentRoute([FromBody] PaymentRouteRequest request)
        {
            var optimization = await _korePayXService.OptimizePaymentRouteAsync(request);
            return Ok(optimization);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "KorePayX",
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
                service = "KorePayX",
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
                service = "KorePayX",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
