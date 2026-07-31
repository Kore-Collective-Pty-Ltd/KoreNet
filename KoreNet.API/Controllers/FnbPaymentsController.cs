using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// KoreNet proxy for FNB domestic payment rails (RTC, immediate, EFT) and status/history.
    /// Maps to FNB: POST /payments/rtc, /payments/immediate, /eft/payments;
    /// GET /payments/status/{instructionId}, /payments/history.
    /// </summary>
    [ApiController]
    [Authorize]
    [Route("api/v1/fnb")]
    public class FnbPaymentsController : ControllerBase
    {
        private readonly IFnbApiService _fnbApi;
        private readonly ILogger<FnbPaymentsController> _logger;
        private readonly IConfiguration _configuration;

        public FnbPaymentsController(
            IFnbApiService fnbApi,
            ILogger<FnbPaymentsController> logger,
            IConfiguration configuration)
        {
            _fnbApi = fnbApi;
            _logger = logger;
            _configuration = configuration;
        }

        /// <summary>FNB RTC (Real-Time Clearing) � domestic ZAR same-day.</summary>
        [HttpPost("payments/rtc")]
        public async Task<IActionResult> SubmitRtc([FromBody] FnbRtcPaymentRequest request, CancellationToken cancellationToken)
        {
            return await SubmitAsync("rtc", request, cancellationToken);
        }

        /// <summary>FNB immediate payment rail.</summary>
        [HttpPost("payments/immediate")]
        public async Task<IActionResult> SubmitImmediate([FromBody] FnbRtcPaymentRequest request, CancellationToken cancellationToken)
        {
            return await SubmitAsync("immediate", request, cancellationToken);
        }

        /// <summary>FNB EFT batch-style domestic payment.</summary>
        [HttpPost("eft/payments")]
        public async Task<IActionResult> SubmitEft([FromBody] FnbRtcPaymentRequest request, CancellationToken cancellationToken)
        {
            return await SubmitAsync("eft", request, cancellationToken);
        }

        [HttpGet("payments/status/{instructionId}")]
        public async Task<IActionResult> GetStatus(string instructionId, CancellationToken cancellationToken)
        {
            try
            {
                var result = await _fnbApi.GetPaymentStatusAsync(instructionId, cancellationToken);
                return MapResult(result);
            }
            catch (InvalidOperationException ex) when (ex.Message.Contains("OAuth", StringComparison.OrdinalIgnoreCase))
            {
                return StatusCode(502, new { success = false, error = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FNB] status failed for {InstructionId}", instructionId);
                return StatusCode(502, new { success = false, error = ex.Message });
            }
        }

        [HttpGet("payments/history")]
        public async Task<IActionResult> GetHistory(
            [FromQuery] string? accountNumber,
            [FromQuery] DateTime? from,
            [FromQuery] DateTime? to,
            CancellationToken cancellationToken)
        {
            try
            {
                var result = await _fnbApi.GetPaymentHistoryAsync(accountNumber, from, to, cancellationToken);
                return MapResult(result);
            }
            catch (InvalidOperationException ex) when (ex.Message.Contains("OAuth", StringComparison.OrdinalIgnoreCase))
            {
                return StatusCode(502, new { success = false, error = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FNB] history failed");
                return StatusCode(502, new { success = false, error = ex.Message });
            }
        }

        private async Task<IActionResult> SubmitAsync(string channel, FnbRtcPaymentRequest request, CancellationToken cancellationToken)
        {
            // Fail-closed: these three rails put value-bearing instructions on FNB's wire, so a
            // provisioned transport certificate alone must not be sufficient to arm them.
            var live = Environment.GetEnvironmentVariable("FNB_PAYMENTS_LIVE")
                ?? _configuration["FnbApi:PaymentsLive"];
            if (!IsEnabled(live))
            {
                _logger.LogWarning(
                    "[FNB:{Channel}] live dispatch disabled; instruction not transmitted KoreId={KoreId} UETR={Uetr}",
                    channel, request.KoreId, request.Uetr);
                return BadRequest(new
                {
                    success = false,
                    error = "FNB live payment dispatch is disabled. Set FNB_PAYMENTS_LIVE=1 or FnbApi:PaymentsLive=true.",
                    channel,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    bankInstructionSent = false
                });
            }

            try
            {
                var correlationId = request.CorrelationId ?? HttpContext.TraceIdentifier;
                _logger.LogInformation(
                    "[FNB:{Channel}] KoreId={KoreId} UETR={Uetr} Amount={Amount} CorrelationId={CorrelationId}",
                    channel, request.KoreId, request.Uetr, request.Amount, correlationId);

                var result = channel switch
                {
                    "immediate" => await _fnbApi.SubmitImmediatePaymentAsync(request, cancellationToken),
                    "eft" => await _fnbApi.SubmitEftPaymentAsync(request, cancellationToken),
                    _ => await _fnbApi.SubmitRtcPaymentAsync(request, cancellationToken)
                };

                return MapResult(result);
            }
            catch (InvalidOperationException ex) when (ex.Message.Contains("OAuth", StringComparison.OrdinalIgnoreCase))
            {
                return StatusCode(502, new { success = false, error = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FNB:{Channel}] submit failed KoreId={KoreId}", channel, request.KoreId);
                return StatusCode(502, new { success = false, error = ex.Message });
            }
        }

        private IActionResult MapResult(FnbPaymentResult result)
        {
            if (result.Success)
            {
                return Ok(new
                {
                    success = true,
                    instructionId = result.InstructionId,
                    status = result.Status,
                    channel = result.Channel,
                    data = result.Raw
                });
            }

            var status = result.HttpStatus is >= 400 and < 600 ? result.HttpStatus : 502;
            return StatusCode(status, new
            {
                success = false,
                instructionId = result.InstructionId,
                status = result.Status,
                channel = result.Channel,
                error = result.Error,
                data = result.Raw
            });
        }

        private static bool IsEnabled(string? raw) =>
            raw is "1" or "true" or "TRUE" or "yes" or "on";
    }
}
