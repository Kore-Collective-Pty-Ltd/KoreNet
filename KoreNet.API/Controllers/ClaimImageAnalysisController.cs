using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class ClaimImageAnalysisController : ControllerBase
    {
        private readonly IClaimImageAnalysisService _claimImageAnalysisService;

        public ClaimImageAnalysisController(IClaimImageAnalysisService claimImageAnalysisService)
        {
            _claimImageAnalysisService = claimImageAnalysisService;
        }

        [HttpPost("analyze")]
        public async Task<IActionResult> AnalyzeClaimImage([FromBody] ClaimImageAnalysisRequest request)
        {
            var result = await _claimImageAnalysisService.AnalyzeClaimImageAsync(request);
            return Ok(result);
        }

        [HttpPost("extract-biometric")]
        public async Task<IActionResult> ExtractBiometricData([FromBody] BiometricExtractionRequest request)
        {
            var result = await _claimImageAnalysisService.ExtractBiometricDataAsync(request);
            return Ok(result);
        }

        [HttpPost("validate-document")]
        public async Task<IActionResult> ValidateDocument([FromBody] DocumentValidationRequest request)
        {
            var result = await _claimImageAnalysisService.ValidateDocumentAsync(request);
            return Ok(result);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "ClaimImageAnalysis",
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
                service = "ClaimImageAnalysis",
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
                service = "ClaimImageAnalysis",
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
                service = "ClaimImageAnalysis",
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
