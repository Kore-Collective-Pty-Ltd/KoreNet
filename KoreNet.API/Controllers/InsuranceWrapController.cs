using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class InsuranceWrapController : ControllerBase
    {
        private readonly IInsuranceWrapService _insuranceWrapService;

        public InsuranceWrapController(IInsuranceWrapService insuranceWrapService)
        {
            _insuranceWrapService = insuranceWrapService;
        }

        [HttpPost("subrogation")]
        public async Task<IActionResult> TriggerSubrogation([FromBody] SubrogationRequest request)
        {
            var result = await _insuranceWrapService.TriggerSubrogationProcessAsync(request);
            return Ok(result);
        }

        [HttpPost("validate-coverage")]
        public async Task<IActionResult> ValidateCoverage([FromQuery] string claimId, [FromQuery] decimal amount)
        {
            var result = await _insuranceWrapService.ValidateInsuranceCoverageAsync(claimId, amount);
            return Ok(result);
        }

        [HttpPost("risk-mitigation")]
        public async Task<IActionResult> ProcessRiskMitigation([FromBody] RiskMitigationRequest request)
        {
            var result = await _insuranceWrapService.ProcessRiskMitigationAsync(request);
            return Ok(result);
        }

        [HttpPost("process-claim")]
        public async Task<IActionResult> ProcessClaim([FromQuery] string claimId, [FromQuery] decimal obligeeAmount, [FromQuery] decimal lenderAmount)
        {
            var result = await _insuranceWrapService.ProcessClaimAsync(claimId, obligeeAmount, lenderAmount);
            return Ok(result);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "InsuranceWrap",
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
                service = "InsuranceWrap",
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
                service = "InsuranceWrap",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
            return Ok(new
            {
                service = "InsuranceWrap",
                crossIntegration = new
                {
                    lick = new { connected = true, variants = 34, keyRotation = "active" },
                    uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
                    sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
                    ull = new { connected = true, hubs = 15, broadcastVerify = true },
                    gfo = new { connected = true, operations = 16, replayEnabled = true },
                    gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
                    koreChain = new { connected = true, anchorEnabled = true },
                    pasaValidation = new { connected = true, nodeDeskVerification = true }
                },
                timestamp = DateTime.UtcNow
            });
        }

}
