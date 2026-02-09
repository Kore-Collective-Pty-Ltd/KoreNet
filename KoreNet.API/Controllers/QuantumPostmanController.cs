using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("qpm/v3")]
    public class QuantumPostmanController : ControllerBase
    {
        private readonly IQuantumPostmanService _postmanService;

        public QuantumPostmanController(IQuantumPostmanService postmanService)
        {
            _postmanService = postmanService;
        }

        [HttpPost("transfer")]
        public async Task<IActionResult> ProcessLayer3Transfer([FromBody] QuantumPostmanRequest request)
        {
            var result = await _postmanService.ProcessLayer3TransferAsync(request);
            return Ok(result);
        }

        [HttpPost("instruments")]
        public async Task<IActionResult> ValidateInstruments([FromBody] InstrumentValidationRequest request)
        {
            var result = await _postmanService.ValidateInstrumentAsync(request);
            return Ok(result);
        }

        [HttpPost("escrow")]
        public async Task<IActionResult> ProcessEscrowServices([FromBody] QuantumPostmanRequest request)
        {
            request.Instruments.Add("ESCROW_SERVICE");
            var result = await _postmanService.ProcessLayer3TransferAsync(request);
            return Ok(result);
        }

        [HttpPost("funds-movement")]
        public async Task<IActionResult> ProcessFundsMovement([FromBody] FundsMovementRequest request)
        {
            var result = await _postmanService.ProcessFundsMovementAsync(request);
            return Ok(result);
        }

        [HttpPost("compliance")]
        public async Task<IActionResult> ValidateCompliance([FromBody] ComplianceValidationRequest request)
        {
            var result = await _postmanService.ValidateComplianceAsync(request);
            return Ok(result);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "QuantumPostman",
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
                service = "QuantumPostman",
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
                service = "QuantumPostman",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
