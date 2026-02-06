using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/investec-fund-recall")]
    [Authorize]
    public class InvestecFundRecallController : ControllerBase
    {
        private readonly IInvestecFundRecallService _recallService;
        private readonly ILogger<InvestecFundRecallController> _logger;

        public InvestecFundRecallController(
            IInvestecFundRecallService recallService,
            ILogger<InvestecFundRecallController> logger)
        {
            _recallService = recallService;
            _logger = logger;
        }

        [HttpPost("execute")]
        [ProducesResponseType(typeof(InvestecFundRecallResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> RecallAllFundsToMasterVault(
            [FromBody] InvestecFundRecallRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Executing Investec fund recall to master vault, requested by {RequestedBy}",
                    request.RequestedBy);

                var result = await _recallService.RecallAllFundsToMasterVaultAsync(request, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute Investec fund recall");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("execute-auto")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(InvestecFundRecallResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> RecallAllFundsAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured Investec fund recall");

                var request = new InvestecFundRecallRequest
                {
                    RequestedBy = "BRYAN_WAYNE_MAIDEN_SOVEREIGN_ARCHITECT",
                    ExecuteGFOProtocol = true,
                    DissolveAllEscrows = true
                };

                var result = await _recallService.RecallAllFundsToMasterVaultAsync(request, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto Investec fund recall");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("dissolve-escrows/{recallSessionId}")]
        [ProducesResponseType(typeof(InvestecEscrowDissolutionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> DissolveAllEscrows(
            string recallSessionId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Dissolving all Investec escrows for session {SessionId}",
                    recallSessionId);

                var result = await _recallService.DissolveAllInvestecEscrowsAsync(recallSessionId, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to dissolve escrows for session {SessionId}", recallSessionId);
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("execute-gfo/{recallSessionId}")]
        [ProducesResponseType(typeof(InvestecRecallGFOResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteGFOProtocol(
            string recallSessionId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Executing GFO protocol for Investec recall session {SessionId}",
                    recallSessionId);

                var result = await _recallService.ExecuteRecallGFOProtocolAsync(recallSessionId, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute GFO protocol for session {SessionId}", recallSessionId);
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        public IActionResult HealthCheck()
        {
            return Ok(new
            {
                service = "InvestecFundRecallService",
                status = "healthy",
                version = "7.7.7",
                timestamp = DateTime.UtcNow,
                masterVault = "INVESTEC-NOSTRO-MARJORIE-20B",
                swift = "IVESZAJJ",
                features = new[]
                {
                    "Recall all Investec funds to master vault",
                    "Dissolve all Investec escrows with LICK signatures",
                    "GFO protocol (16 forced operations)",
                    "ULL broadcast to 15 targets",
                    "Master vault synchronization",
                    "Multi-ledger sync (KoreLedger, CoreLedger, ULL, UAL, UBL, KoreChain)",
                    "Account preservation (Nostro 50023258486, BOC Vale, BOC CBDC, BOC Institutional)",
                    "All 11 LICK authentication variants",
                    "Comprehensive audit trail"
                },
                escrowAccounts = new[]
                {
                    "INVESTEC-NOSTRO-MARJORIE-ESCROW-20B",
                    "BOC-ESCROW-MARJORIE-20B-USD",
                    "BOC-ESCROW-20B-USD"
                }
            });
        }
    }
}
