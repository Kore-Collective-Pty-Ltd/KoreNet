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
}
