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
            catch (InvalidOperationException ex) when (ex.Message.Contains("not configured"))
            {
                _logger.LogError(ex, "OpenBanking provider not configured");
                return StatusCode(503, new { error = "provider_not_configured", message = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error authorizing consent");
                return StatusCode(500, new { error = "internal_error", message = "Unable to authorize consent" });
            }
        }

        [HttpGet("consent/callback")]
        [AllowAnonymous]
        public async Task<IActionResult> ConsentCallback([FromQuery] string code, [FromQuery] string state, [FromQuery] string? error)
        {
            try
            {
                if (!string.IsNullOrEmpty(error))
                {
                    _logger.LogWarning("Consent callback received error: {Error}", error);
                    return Redirect($"https://bank.korenet.cloud?error={Uri.EscapeDataString(error)}");
                }

                if (string.IsNullOrEmpty(code) || string.IsNullOrEmpty(state))
                {
                    return BadRequest(new { error = "invalid_request", message = "Missing code or state parameter" });
                }

                var consent = await _openBankingService.ExchangeCodeForTokenAsync(code, state);

                if (consent == null)
                {
                    return NotFound(new { error = "consent_not_found", message = "Consent not found for state" });
                }

                return Redirect($"https://bank.korenet.cloud?consent_id={consent.ConsentId}&status=authorized");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing consent callback");
                return Redirect($"https://bank.korenet.cloud?error=callback_failed");
            }
        }

        [HttpGet("consents")]
        public async Task<IActionResult> GetUserConsents([FromQuery] string userId)
        {
            try
            {
                if (string.IsNullOrEmpty(userId))
                {
                    return BadRequest(new { error = "invalid_request", message = "userId parameter is required" });
                }

                var consents = await _openBankingService.GetUserConsentsAsync(userId);

                return Ok(new
                {
                    consents = consents.Select(c => new
                    {
                        consent_id = c.ConsentId,
                        bank_name = c.BankName,
                        provider = c.Provider,
                        status = c.Status,
                        created_at = c.CreatedAt,
                        expires_at = c.ExpiresAt
                    })
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting user consents");
                return StatusCode(500, new { error = "internal_error", message = "Unable to get consents" });
            }
        }

        [HttpDelete("consents/{consentId}")]
        public async Task<IActionResult> RevokeConsent(string consentId)
        {
            try
            {
                var success = await _openBankingService.RevokeConsentAsync(consentId);

                if (!success)
                {
                    return NotFound(new { error = "consent_not_found", message = "Consent not found" });
                }

                return Ok(new { status = "revoked", consent_id = consentId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error revoking consent");
                return StatusCode(500, new { error = "internal_error", message = "Unable to revoke consent" });
            }
        }
    }
}
