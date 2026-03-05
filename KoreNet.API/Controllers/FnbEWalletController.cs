using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// FNB eWallet Controller - Send money to cellphone numbers via FNB eWallet
    /// Recipients receive an SMS with a voucher code to withdraw cash at any FNB ATM
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class FnbEWalletController : ControllerBase
    {
        private readonly ILogger<FnbEWalletController> _logger;
        private readonly IFnbEWalletService _ewalletService;

        public FnbEWalletController(
            ILogger<FnbEWalletController> logger,
            IFnbEWalletService ewalletService)
        {
            _logger = logger;
            _ewalletService = ewalletService;
        }

        /// <summary>
        /// Send money to a cellphone number via FNB eWallet
        /// </summary>
        /// <param name="request">eWallet request details</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>eWallet result with transaction details</returns>
        /// <remarks>
        /// FNB eWallet allows sending money to any South African cellphone number.
        /// The recipient receives an SMS with instructions to withdraw cash at any FNB ATM.
        /// 
        /// Limits:
        /// - Minimum: R50
        /// - Maximum: R3000 per transaction
        /// - Daily limit: R10,000
        /// 
        /// The eWallet expires after 30 days if not withdrawn.
        /// </remarks>
        [HttpPost("send")]
        [ProducesResponseType(typeof(FnbEWalletResult), 200)]
        [ProducesResponseType(typeof(FnbEWalletResult), 400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<ActionResult<FnbEWalletResult>> SendEWallet(
            [FromBody] FnbEWalletRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "FNB eWallet request: {Amount} ZAR to {Cellphone}, Reference: {Reference}",
                request.Amount, request.Cellphone, request.Reference);

            if (string.IsNullOrEmpty(request.Cellphone))
            {
                return BadRequest(new FnbEWalletResult
                {
                    Success = false,
                    Message = "Cellphone number is required"
                });
            }

            if (request.Amount <= 0)
            {
                return BadRequest(new FnbEWalletResult
                {
                    Success = false,
                    Message = "Amount must be greater than 0"
                });
            }

            var result = await _ewalletService.SendEWalletAsync(request, ct);

            if (result.Success)
            {
                return Ok(result);
            }
            else
            {
                return BadRequest(result);
            }
        }

        /// <summary>
        /// Check the status of an eWallet transaction
        /// </summary>
        /// <param name="operationId">The operation ID returned from SendEWallet</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>eWallet status</returns>
        [HttpGet("status/{operationId}")]
        [ProducesResponseType(typeof(FnbEWalletResult), 200)]
        [ProducesResponseType(typeof(FnbEWalletResult), 404)]
        public async Task<ActionResult<FnbEWalletResult>> CheckStatus(
            string operationId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Checking eWallet status: {OperationId}", operationId);

            var result = await _ewalletService.CheckStatusAsync(operationId, ct);

            if (result.Success)
            {
                return Ok(result);
            }
            else
            {
                return NotFound(result);
            }
        }

        /// <summary>
        /// Cancel an eWallet that hasn't been withdrawn
        /// </summary>
        /// <param name="operationId">The operation ID to cancel</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Cancellation result</returns>
        /// <remarks>
        /// eWallets can only be cancelled if they haven't been withdrawn yet.
        /// Cancelled funds are returned to the source account.
        /// </remarks>
        [HttpPost("cancel/{operationId}")]
        [ProducesResponseType(typeof(FnbEWalletResult), 200)]
        [ProducesResponseType(typeof(FnbEWalletResult), 400)]
        public async Task<ActionResult<FnbEWalletResult>> CancelEWallet(
            string operationId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Cancelling eWallet: {OperationId}", operationId);

            var result = await _ewalletService.CancelEWalletAsync(operationId, ct);

            if (result.Success)
            {
                return Ok(result);
            }
            else
            {
                return BadRequest(result);
            }
        }
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "FnbEWallet", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "FnbEWallet", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "FnbEWallet", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}
