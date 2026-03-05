using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("e2e/v1")]
    public class EntryToEntryController : ControllerBase
    {
        private readonly IEntryToEntryService _e2eService;

        public EntryToEntryController(IEntryToEntryService e2eService)
        {
            _e2eService = e2eService;
        }

        [HttpPost("begin")]
        public async Task<IActionResult> BeginE2ETransaction([FromBody] E2EInitiationRequest request)
        {
            var result = await _e2eService.BeginE2ETransactionAsync(request);
            return Ok(result);
        }

        [HttpPost("seal")]
        public async Task<IActionResult> SealE2ETransaction([FromBody] E2EFinalityRequest request)
        {
            var result = await _e2eService.SealE2ETransactionAsync(request);
            return Ok(result);
        }

        [HttpPost("proof")]
        public async Task<IActionResult> GenerateFreedomProof([FromBody] E2EProofRequest request)
        {
            var result = await _e2eService.GenerateFreedomProofAsync(request);
            return Ok(result);
        }

        [HttpPost("quantum-handshake")]
        public async Task<IActionResult> ExecuteQuantumHandshake([FromBody] QuantumHandshakeRequest request)
        {
            var result = await _e2eService.ExecuteQuantumHandshakeAsync(request);
            return Ok(result);
        }

        [HttpPost("ending-settlement")]
        public async Task<IActionResult> ProcessEndingSettlement([FromBody] EndingSettlementRequest request)
        {
            var result = await _e2eService.ProcessEndingSettlementAsync(request);
            return Ok(result);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "EntryToEntry",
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
                service = "EntryToEntry",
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
                service = "EntryToEntry",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
