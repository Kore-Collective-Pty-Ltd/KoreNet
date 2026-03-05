using System;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/bank")]
    [Authorize]
    public class NvcTrustBankController : ControllerBase
    {
        private readonly INvcTrustBankService _service;
        private readonly ILogger<NvcTrustBankController> _logger;

        public NvcTrustBankController(
            INvcTrustBankService service,
            ILogger<NvcTrustBankController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("create-vault")]
        public async Task<IActionResult> CreateVault([FromBody] BankVaultCreationRequest request)
        {
            try
            {
                _logger.LogInformation("[NVC-API] Vault creation request received");
                var result = await _service.CreateVaultAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[NVC-API] Error creating vault");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("pull-liquidity")]
        public async Task<IActionResult> PullLiquidity([FromBody] BankLiquidityPullRequest request)
        {
            try
            {
                _logger.LogInformation("[NVC-API] Liquidity pull request received");
                var result = await _service.PullLiquidityAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[NVC-API] Error pulling liquidity");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("generate-pacs008")]
        public async Task<IActionResult> GeneratePacs008([FromBody] BankPacs008Request request)
        {
            try
            {
                _logger.LogInformation("[NVC-API] PACS.008 generation request received");
                var result = await _service.GeneratePacs008MessageAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[NVC-API] Error generating PACS.008");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("broadcast-wallet")]
        public async Task<IActionResult> BroadcastWallet([FromBody] BankBroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("[NVC-API] Wallet broadcast request received");
                var result = await _service.BroadcastWalletSubmissionAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[NVC-API] Error broadcasting wallet");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("submit-payment")]
        public async Task<IActionResult> SubmitPayment([FromBody] BankPaymentSubmissionRequest request)
        {
            try
            {
                _logger.LogInformation("[NVC-API] Payment submission request received");
                var result = await _service.SubmitPaymentAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[NVC-API] Error submitting payment");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "NVC Trust Bank API",
                status = "healthy",
                timestamp = DateTime.UtcNow
            });
        }

    }
}
