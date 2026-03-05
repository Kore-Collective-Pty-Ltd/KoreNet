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
    [Route("api/bank-of-america")]
    [Authorize]
    public class DstarBankOfAmericaController : ControllerBase
    {
        private readonly IDstarBankOfAmericaService _service;
        private readonly ILogger<DstarBankOfAmericaController> _logger;

        public DstarBankOfAmericaController(
            IDstarBankOfAmericaService service,
            ILogger<DstarBankOfAmericaController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("create-vault")]
        public async Task<IActionResult> CreateVault([FromBody] BofAVaultCreationRequest request)
        {
            try
            {
                _logger.LogInformation("[DSTAR-API] Vault creation request received");
                var result = await _service.CreateVaultAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[DSTAR-API] Error creating vault");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("pull-liquidity")]
        public async Task<IActionResult> PullLiquidity([FromBody] BofALiquidityPullRequest request)
        {
            try
            {
                _logger.LogInformation("[DSTAR-API] Liquidity pull request received");
                var result = await _service.PullLiquidityAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[DSTAR-API] Error pulling liquidity");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("generate-pacs008")]
        public async Task<IActionResult> GeneratePacs008([FromBody] BofAPacs008Request request)
        {
            try
            {
                _logger.LogInformation("[DSTAR-API] PACS.008 generation request received");
                var result = await _service.GeneratePacs008MessageAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[DSTAR-API] Error generating PACS.008");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("broadcast-wallet")]
        public async Task<IActionResult> BroadcastWallet([FromBody] BofABroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("[DSTAR-API] Wallet broadcast request received");
                var result = await _service.BroadcastWalletSubmissionAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[DSTAR-API] Error broadcasting wallet");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("submit-payment")]
        public async Task<IActionResult> SubmitPayment([FromBody] BofAPaymentRequest request)
        {
            try
            {
                _logger.LogInformation("[DSTAR-API] Payment submission request received");
                var result = await _service.SubmitPaymentAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[DSTAR-API] Error submitting payment");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "DSTAR Bank of America API",
                status = "healthy",
                timestamp = DateTime.UtcNow
            });
        }

    }
}
