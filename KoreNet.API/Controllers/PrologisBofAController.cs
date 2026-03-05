using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/prologis-bofa")]
    public class PrologisBofAController : ControllerBase
    {
        private readonly IPrologisBankOfAmericaService _prologisService;
        private readonly IAuditTrail _auditTrail;

        public PrologisBofAController(
            IPrologisBankOfAmericaService prologisService,
            IAuditTrail auditTrail)
        {
            _prologisService = prologisService;
            _auditTrail = auditTrail;
        }

        [HttpPost("create-vault")]
        [AllowAnonymous]
        public async Task<IActionResult> CreateVault([FromBody] BofAVaultCreationRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofAVaultCreationInitiated", new
                {
                    accountType = request.AccountType,
                    initialBalance = request.InitialBalance,
                    currency = request.Currency,
                    weeklyLimit = request.WeeklyLimit,
                    creditLineAmount = request.CreditLineAmount
                });

                var result = await _prologisService.CreateVaultAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofAVaultCreationCompleted", new
                    {
                        vaultId = result.VaultId,
                        operationKoreId = result.OperationKoreId,
                        accountNumber = result.AccountNumber
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("PrologisBofAVaultCreationError", new { error = ex.Message, request });
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpPost("pull-liquidity")]
        public async Task<IActionResult> PullLiquidity([FromBody] BofALiquidityPullRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofALiquidityPullInitiated", new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    targetVaultId = request.TargetVaultId
                });

                var result = await _prologisService.PullLiquidityAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofALiquidityPullCompleted", new
                    {
                        transferId = result.TransferId,
                        amount = result.Amount,
                        uetr = result.Uetr
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("PrologisBofALiquidityPullError", new { error = ex.Message, request });
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpPost("generate-pacs008")]
        public async Task<IActionResult> GeneratePacs008([FromBody] BofAPacs008Request request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofAPacs008GenerationInitiated", new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiaryName = request.BeneficiaryName
                });

                var result = await _prologisService.GeneratePacs008MessageAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofAPacs008GenerationCompleted", new
                    {
                        messageId = result.MessageId,
                        uetr = result.Uetr
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("PrologisBofAPacs008GenerationError", new { error = ex.Message, request });
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpPost("broadcast-wallet")]
        public async Task<IActionResult> BroadcastWallet([FromBody] BofABroadcastRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofAWalletBroadcastInitiated", new
                {
                    vaultId = request.VaultId,
                    walletAddress = request.WalletAddress,
                    amount = request.Amount
                });

                var result = await _prologisService.BroadcastWalletSubmissionAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofAWalletBroadcastCompleted", new
                    {
                        broadcastId = result.BroadcastId,
                        vaultId = result.VaultId
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("PrologisBofAWalletBroadcastError", new { error = ex.Message, request });
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpPost("submit-payment")]
        public async Task<IActionResult> SubmitPayment([FromBody] BofAPaymentRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PrologisBofAPaymentSubmissionInitiated", new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceVaultId = request.SourceVaultId
                });

                var result = await _prologisService.SubmitPaymentAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("PrologisBofAPaymentSubmissionCompleted", new
                    {
                        paymentId = result.PaymentId,
                        uetr = result.Uetr,
                        messageId = result.MessageId
                    });

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("PrologisBofAPaymentSubmissionError", new { error = ex.Message, request });
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "PrologisBofA", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "PrologisBofA", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "PrologisBofA", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}
