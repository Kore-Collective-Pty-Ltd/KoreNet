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
    public class PrologisBankOfAmericaController : ControllerBase
    {
        private readonly IPrologisBankOfAmericaService _service;
        private readonly ILogger<PrologisBankOfAmericaController> _logger;

        public PrologisBankOfAmericaController(
            IPrologisBankOfAmericaService service,
            ILogger<PrologisBankOfAmericaController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("create-vault")]
        public async Task<IActionResult> CreateVault([FromBody] BofAVaultCreationRequest request)
        {
            try
            {
                _logger.LogInformation("[PROLOGIS-API] Vault creation request received");
                var result = await _service.CreateVaultAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PROLOGIS-API] Error creating vault");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("pull-liquidity")]
        public async Task<IActionResult> PullLiquidity([FromBody] BofALiquidityPullRequest request)
        {
            try
            {
                _logger.LogInformation("[PROLOGIS-API] Liquidity pull request received");
                var result = await _service.PullLiquidityAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PROLOGIS-API] Error pulling liquidity");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("generate-pacs008")]
        public async Task<IActionResult> GeneratePacs008([FromBody] BofAPacs008Request request)
        {
            try
            {
                _logger.LogInformation("[PROLOGIS-API] PACS.008 generation request received");
                var result = await _service.GeneratePacs008MessageAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PROLOGIS-API] Error generating PACS.008");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("broadcast-wallet")]
        public async Task<IActionResult> BroadcastWallet([FromBody] BofABroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("[PROLOGIS-API] Wallet broadcast request received");
                var result = await _service.BroadcastWalletSubmissionAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PROLOGIS-API] Error broadcasting wallet");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("submit-payment")]
        public async Task<IActionResult> SubmitPayment([FromBody] BofAPaymentRequest request)
        {
            try
            {
                _logger.LogInformation("[PROLOGIS-API] Payment submission request received");
                var result = await _service.SubmitPaymentAsync(request);
                
                if (result.Success)
                {
                    return Ok(result);
                }
                
                return BadRequest(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PROLOGIS-API] Error submitting payment");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Prologis Bank of America API",
                status = "healthy",
                timestamp = DateTime.UtcNow
            });
        }

    }
}
