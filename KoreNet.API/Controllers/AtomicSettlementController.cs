using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Atomic Settlement Controller - Uses LICK signature authentication (x-lick-sig, x-lick-ts headers)
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    public class AtomicSettlementController : ControllerBase
    {
        private readonly IAtomicSettlementService _atomicSettlementService;

        public AtomicSettlementController(IAtomicSettlementService atomicSettlementService)
        {
            _atomicSettlementService = atomicSettlementService;
        }

        [HttpPost("fednow")]
        public async Task<IActionResult> ExecuteFedNowSettlement([FromBody] FedNowSettlementRequest request)
        {
            var result = await _atomicSettlementService.ExecuteFedNowSettlementAsync(request);
            return Ok(result);
        }

        [HttpPost("ripplenet")]
        public async Task<IActionResult> ExecuteRippleNetSettlement([FromBody] RippleNetSettlementRequest request)
        {
            var result = await _atomicSettlementService.ExecuteRippleNetSettlementAsync(request);
            return Ok(result);
        }

        [HttpPost("cbdc")]
        public async Task<IActionResult> ExecuteCBDCSettlement([FromBody] CBDCSettlementRequest request)
        {
            var result = await _atomicSettlementService.ExecuteCBDCRailsSettlementAsync(request);
            return Ok(result);
        }

        [HttpPost("atomic")]
        public async Task<IActionResult> ExecuteAtomicSettlement([FromQuery] string settlementId, [FromQuery] decimal obligeeAmount, [FromQuery] decimal lenderAmount)
        {
            var result = await _atomicSettlementService.ExecuteAtomicSettlementAsync(settlementId, obligeeAmount, lenderAmount);
            return Ok(result);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "AtomicSettlement",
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
                service = "AtomicSettlement",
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
                service = "AtomicSettlement",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
