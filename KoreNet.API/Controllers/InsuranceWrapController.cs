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
    }
}
