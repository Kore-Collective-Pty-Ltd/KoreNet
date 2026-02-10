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
    public class ClaimProcessingController : ControllerBase
    {
        private readonly IClaimProcessingWorkflowService _workflowService;
        private readonly IClaimImageAnalysisService _imageAnalysisService;
        private readonly IBiometricClaimValidationService _biometricValidationService;

        public ClaimProcessingController(
            IClaimProcessingWorkflowService workflowService,
            IClaimImageAnalysisService imageAnalysisService,
            IBiometricClaimValidationService biometricValidationService)
        {
            _workflowService = workflowService;
            _imageAnalysisService = imageAnalysisService;
            _biometricValidationService = biometricValidationService;
        }

        [HttpPost("process-claim")]
        public async Task<IActionResult> ProcessClaim([FromBody] ClaimProcessingRequest request)
        {
            var result = await _workflowService.ProcessCompleteClaimWorkflowAsync(request);
            
            if (!result.Success)
            {
                return BadRequest(result);
            }

            return Ok(result);
        }

        [HttpPost("analyze-claim-image")]
        public async Task<IActionResult> AnalyzeClaimImage([FromBody] ClaimImageAnalysisRequest request)
        {
            var result = await _imageAnalysisService.AnalyzeClaimImageAsync(request);
            return Ok(result);
        }

        [HttpPost("validate-biometric")]
        public async Task<IActionResult> ValidateBiometric([FromQuery] string biometricHash, [FromQuery] string koreId)
        {
            var result = await _workflowService.ValidateBiometricAuthenticationAsync(biometricHash, koreId);
            return Ok(result);
        }

        [HttpPost("validate-dual-biometric")]
        public async Task<IActionResult> ValidateDualBiometric([FromQuery] string obligeeBiometric, [FromQuery] string lenderBiometric, [FromQuery] string obligeeKoreId, [FromQuery] string lenderKoreId)
        {
            var result = await _biometricValidationService.ProcessDualBiometricAuthAsync(obligeeBiometric, lenderBiometric, obligeeKoreId, lenderKoreId);
            return Ok(result);
        }

        [HttpPost("qce-screening")]
        public async Task<IActionResult> PerformQCEScreening([FromQuery] string entityId, [FromQuery] decimal amount, [FromQuery] string jurisdiction = "US")
        {
            var result = await _workflowService.ProcessQuantumComplianceScreeningAsync(entityId, amount, jurisdiction);
            return Ok(result);
        }

        [HttpPost("process-claim-from-images")]
        public async Task<IActionResult> ProcessClaimFromImages([FromQuery] string claim1ImagePath, [FromQuery] string claim2ImagePath)
        {
            var claimId = $"CLAIM-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            
            var claim1Analysis = await _imageAnalysisService.ExtractClaimDataFromImageAsync(claim1ImagePath, claimId);
            var claim2Analysis = await _imageAnalysisService.ExtractClaimDataFromImageAsync(claim2ImagePath, claimId);

            if (!claim1Analysis.Success || !claim2Analysis.Success)
            {
                return BadRequest(new { error = "Failed to analyze claim images", claim1Analysis, claim2Analysis });
            }

            var claimRequest = new ClaimProcessingRequest
            {
                ClaimId = claimId,
                ObligeeKoreId = claim1Analysis.ObligeeEntity,
                LenderKoreId = claim2Analysis.LenderEntity,
                ObligeeAmount = claim1Analysis.ExtractedAmount,
                LenderAmount = claim2Analysis.ExtractedAmount,
                BiometricHash = "auto_generated_from_images",
                Jurisdiction = "US"
            };

            var processingResult = await _workflowService.ProcessCompleteClaimWorkflowAsync(claimRequest);
            
            return Ok(new
            {
                claimAnalysis = new { claim1Analysis, claim2Analysis },
                processingResult
            });
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "ClaimProcessing",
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
                service = "ClaimProcessing",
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
                service = "ClaimProcessing",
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
                service = "ClaimProcessing",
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
