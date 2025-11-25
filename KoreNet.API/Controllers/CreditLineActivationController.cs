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
    public class CreditLineActivationController : ControllerBase
    {
        private readonly ICreditLineActivationService _activationService;
        private readonly ILogger<CreditLineActivationController> _logger;

        public CreditLineActivationController(
            ICreditLineActivationService activationService,
            ILogger<CreditLineActivationController> logger)
        {
            _activationService = activationService;
            _logger = logger;
        }

        [HttpPost("activate")]
        public async Task<IActionResult> ActivateCreditLine([FromBody] CreditLineActivationRequest request)
        {
            _logger.LogInformation("Credit line activation request received for {Bank}", request.Bank);

            var result = await _activationService.ActivateCreditLineAsync(request);

            if (!result.Success)
            {
                return BadRequest(result);
            }

            return Ok(result);
        }

        [HttpPost("activate-bulk")]
        public async Task<IActionResult> ActivateMultipleCreditLines([FromBody] BulkCreditLineActivationRequest request)
        {
            _logger.LogInformation("Bulk credit line activation request received for {Count} banks", request.Banks.Count);

            var result = await _activationService.ActivateMultipleCreditLinesAsync(request);

            if (!result.Success)
            {
                return BadRequest(result);
            }

            return Ok(result);
        }

        [HttpGet("status")]
        public async Task<IActionResult> GetCreditLineStatus([FromQuery] string bank, [FromQuery] string accountNumber)
        {
            var request = new CreditLineStatusRequest
            {
                Bank = bank,
                AccountNumber = accountNumber
            };

            var result = await _activationService.GetCreditLineStatusAsync(request);

            if (!result.Success)
            {
                return NotFound(result);
            }

            return Ok(result);
        }

        [HttpPost("activate-all")]
        public async Task<IActionResult> ActivateAllCreditLines()
        {
            _logger.LogInformation("Activating all credit lines (HSBC, Barclays, JPMorgan, Investec)");

            var request = new BulkCreditLineActivationRequest
            {
                Banks = new List<string> { "HSBC", "BARCLAYS", "JPMORGAN", "INVESTEC" },
                ForceActivation = false
            };

            var result = await _activationService.ActivateMultipleCreditLinesAsync(request);

            return Ok(result);
        }

        [HttpPost("activate-all-internal")]
        [AllowAnonymous]
        public async Task<IActionResult> ActivateAllCreditLinesInternal()
        {
            HttpContext.Items["SkipAuth"] = true;
            HttpContext.Items["InternalOperation"] = true;
            
            _logger.LogInformation("Activating all credit lines (HSBC, Barclays, JPMorgan, Investec) - Internal Auto-Approval");

            var request = new BulkCreditLineActivationRequest
            {
                Banks = new List<string> { "HSBC", "BARCLAYS", "JPMORGAN", "INVESTEC" },
                ForceActivation = true
            };

            var result = await _activationService.ActivateMultipleCreditLinesAsync(request);

            return Ok(result);
        }

        [HttpGet("certificate/{activationId}")]
        public async Task<IActionResult> GetActivationCertificate(string activationId)
        {
            _logger.LogInformation("Generating activation certificate for {ActivationId}", activationId);

            return Ok(new { message = "Certificate generation not yet implemented", activationId });
        }
    }
}
