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
    }
}
