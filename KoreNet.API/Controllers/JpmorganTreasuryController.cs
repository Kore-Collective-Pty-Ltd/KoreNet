using System;
using System.Threading.Tasks;
using KoreNet.API.Helpers;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// JPMorgan treasury payment orders — the execution surface the GlobalPI
    /// outbound runbooks call. Every request arrives gated (signed approval,
    /// confirmation phrase, PNR, kill-switch cleared upstream in the runbook
    /// executor); this controller fails closed on missing inputs and returns
    /// only what the bank-facing service produced. Nothing here marks a
    /// payment settled — SUBMITTED is acceptance, not credit.
    /// </summary>
    [ApiController]
    [Route("api/jpmorgan-treasury")]
    [Authorize]
    public class JpmorganTreasuryController : ControllerBase
    {
        private readonly IJpmorganTreasuryService _treasuryService;
        private readonly ILogger<JpmorganTreasuryController> _logger;

        public JpmorganTreasuryController(
            IJpmorganTreasuryService treasuryService,
            ILogger<JpmorganTreasuryController> logger)
        {
            _treasuryService = treasuryService;
            _logger = logger;
        }

        /// <summary>
        /// Submit a payment order bound to a registered GlobalPI ledger-sync
        /// instruction. The UETR in the body is the end-to-end idempotency key.
        /// </summary>
        [HttpPost("payment-orders")]
        [ProducesResponseType(typeof(JpmorganTreasuryPaymentOrderResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> SubmitPaymentOrder(
            [FromBody] JpmorganTreasuryPaymentOrderRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "[JPM-TREASURY] Payment order request: instruction={InstructionId} uetr={Uetr} rail={Rail} corridor={Corridor}",
                    request?.InstructionId, request?.Uetr, request?.Rail, request?.Corridor);

                if (request == null
                    || string.IsNullOrWhiteSpace(request.InstructionId)
                    || string.IsNullOrWhiteSpace(request.Uetr))
                {
                    return BadRequest(new { success = false, error = "instructionId and uetr are required" });
                }

                if (string.IsNullOrWhiteSpace(request.SenderAccountSecretRef))
                {
                    return BadRequest(new { success = false, error = "senderAccountSecretRef is required" });
                }

                if (string.IsNullOrWhiteSpace(request.BeneficiaryAccountNumber)
                    || string.IsNullOrWhiteSpace(request.BeneficiaryName))
                {
                    return BadRequest(new { success = false, error = "Beneficiary name and account are required" });
                }

                var result = await _treasuryService.SubmitPaymentOrderAsync(request);

                if (!result.Success)
                {
                    // A failed or ambiguous order is UNKNOWN to the caller —
                    // never a clean failure, because the instruction may have
                    // reached the bank. 500 surfaces it for inquiry, not retry.
                    return StatusCode(500, result);
                }

                return Ok(result);
            }
            catch (InvalidOperationException ex)
            {
                _logger.LogError(ex, "[JPM-TREASURY] Payment order refused before submission");
                return StatusCode(500, new { success = false, status = "REFUSED", error = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[JPM-TREASURY] Error submitting payment order");
                throw;
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
    }
}
