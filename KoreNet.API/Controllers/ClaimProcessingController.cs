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
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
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
    }

}
