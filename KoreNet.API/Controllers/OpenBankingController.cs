using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/open-banking")]
    [Authorize]
    [ApiExplorerSettings(GroupName = "openbanking")]
    public class OpenBankingController : ControllerBase
    {
        private readonly IOpenBankingService _openBankingService;
        private readonly IRegionalComplianceService _complianceService;
        private readonly ISettlementRelayService _settlementRelay;
        private readonly ILogger<OpenBankingController> _logger;

        public OpenBankingController(
            IOpenBankingService openBankingService,
            IRegionalComplianceService complianceService,
            ISettlementRelayService settlementRelay,
            ILogger<OpenBankingController> logger)
        {
            _openBankingService = openBankingService;
            _complianceService = complianceService;
            _settlementRelay = settlementRelay;
            _logger = logger;
        }

        [HttpPost("account-information/accounts")]
        public async Task<IActionResult> GetAccountInformation([FromBody] AccountInformationRequest request)
        {
            try
            {
                var region = await _complianceService.DetectRegionAsync(request.ConsentId);
                var validationResult = await _complianceService.ValidateConsentAsync(request.ConsentId, region);

                if (!validationResult.IsValid)
                {
                    return BadRequest(new { error = "invalid_consent", message = validationResult.ErrorMessage });
                }

                var accounts = await _openBankingService.GetAccountsAsync(request.ConsentId, region);

                await _settlementRelay.RelayMessageAsync(new SettlementMessage
                {
                    Type = "account_information_request",
                    Region = region,
                    ConsentId = request.ConsentId,
                    Timestamp = DateTime.UtcNow,
                    Data = accounts
                });

                return Ok(new { accounts, region, compliance_version = validationResult.ComplianceVersion });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing account information request");
                return StatusCode(500, new { error = "internal_error", message = "Unable to process request" });
            }
        }

        [HttpPost("payment-initiation/payments")]
        public async Task<IActionResult> InitiatePayment([FromBody] PaymentInitiationRequest request)
        {
            try
            {
                var region = await _complianceService.DetectRegionAsync(request.ConsentId);
                var validationResult = await _complianceService.ValidatePaymentConsentAsync(request.ConsentId, request.Amount, region);

                if (!validationResult.IsValid)
                {
                    return BadRequest(new { error = "invalid_payment_consent", message = validationResult.ErrorMessage });
                }

                var paymentResult = await _openBankingService.InitiatePaymentAsync(request, region);

                await _settlementRelay.RelayMessageAsync(new SettlementMessage
                {
                    Type = "payment_initiation",
                    Region = region,
                    PaymentId = paymentResult.PaymentId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Timestamp = DateTime.UtcNow,
                    Data = paymentResult
                });

                return Ok(new
                {
                    payment_id = paymentResult.PaymentId,
                    status = paymentResult.Status,
                    region,
                    settlement_reference = paymentResult.SettlementReference
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error initiating payment");
                return StatusCode(500, new { error = "internal_error", message = "Unable to initiate payment" });
            }
        }

        [HttpGet("payment-initiation/payments/{paymentId}/status")]
        public async Task<IActionResult> GetPaymentStatus(string paymentId)
        {
            try
            {
                var paymentStatus = await _openBankingService.GetPaymentStatusAsync(paymentId);

                if (paymentStatus == null)
                {
                    return NotFound(new { error = "payment_not_found", message = "Payment not found" });
                }

                return Ok(new
                {
                    payment_id = paymentId,
                    status = paymentStatus.Status,
                    settlement_status = paymentStatus.SettlementStatus,
                    last_updated = paymentStatus.LastUpdated
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment status for {PaymentId}", paymentId);
                return StatusCode(500, new { error = "internal_error", message = "Unable to get payment status" });
            }
        }

        [HttpPost("webhooks/settlement")]
        [AllowAnonymous]
        public async Task<IActionResult> ReceiveSettlementWebhook([FromBody] SettlementWebhookRequest request)
        {
            try
            {
                var isValid = await _settlementRelay.ValidateWebhookSignatureAsync(request);

                if (!isValid)
                {
                    return Unauthorized(new { error = "invalid_signature", message = "Webhook signature validation failed" });
                }

                await _settlementRelay.ProcessIncomingSettlementAsync(request);

                return Ok(new { status = "processed", timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing settlement webhook");
                return StatusCode(500, new { error = "internal_error", message = "Unable to process webhook" });
            }
        }

        [HttpGet("regions/{region}/compliance")]
        public async Task<IActionResult> GetRegionalCompliance(string region)
        {
            try
            {
                var complianceInfo = await _complianceService.GetComplianceInfoAsync(region);

                if (complianceInfo == null)
                {
                    return NotFound(new { error = "region_not_supported", message = $"Region {region} not supported" });
                }

                return Ok(complianceInfo);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting compliance info for region {Region}", region);
                return StatusCode(500, new { error = "internal_error", message = "Unable to get compliance info" });
            }
        }

        [HttpPost("consent/authorize")]
        public async Task<IActionResult> AuthorizeConsent([FromBody] ConsentAuthorizationRequest request)
        {
            try
            {
                var region = await _complianceService.DetectRegionAsync(request.ConsentId);
                var authResult = await _openBankingService.AuthorizeConsentAsync(request, region);

                return Ok(new
                {
                    consent_id = request.ConsentId,
                    status = authResult.Status,
                    authorization_url = authResult.AuthorizationUrl,
                    expires_at = authResult.ExpiresAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error authorizing consent");
                return StatusCode(500, new { error = "internal_error", message = "Unable to authorize consent" });
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "OpenBanking",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "OpenBanking",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "OpenBanking",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
