using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Investec Open Banking Controller
    /// Comprehensive API for Investec Open Banking integration with all LICK variants,
    /// UV (Universal Visibility), OmniVision, and Celestial Sovereign Quantum Audit
    /// Version 7.7.7 - PRODUCTION READY
    /// </summary>
    [ApiController]
    [Route("api/investec/openbanking")]
    [ApiExplorerSettings(GroupName = "investec-openbanking")]
    public partial class InvestecOpenBankingController : ControllerBase
    {
        private readonly ILogger<InvestecOpenBankingController> _logger;
        private readonly IInvestecOpenBankingService _investecService;

        public InvestecOpenBankingController(
            ILogger<InvestecOpenBankingController> logger,
            IInvestecOpenBankingService investecService)
        {
            _logger = logger;
            _investecService = investecService;
        }

        #region Core Open Banking Endpoints

        /// <summary>
        /// Authenticate with Investec Open Banking API using OAuth2
        /// </summary>
        [HttpPost("auth")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(InvestecAuthResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> Authenticate([FromBody] InvestecAuthRequest request)
        {
            try
            {
                _logger.LogInformation("Investec OAuth2 authentication request received");

                if (string.IsNullOrWhiteSpace(request.ClientId))
                {
                    return BadRequest(new { error = "client_id_required", message = "Client ID is required" });
                }

                var result = await _investecService.AuthenticateAsync(request);

                if (!result.Success)
                {
                    return StatusCode(500, new { error = "authentication_failed", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during Investec authentication");
                return StatusCode(500, new { error = "internal_error", message = "Authentication failed" });
            }
        }

        /// <summary>
        /// Get all accounts linked to the authenticated user
        /// </summary>
        [HttpGet("accounts")]
        [ProducesResponseType(typeof(InvestecAccountsResult), 200)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetAccounts([FromHeader(Name = "Authorization")] string authorization)
        {
            try
            {
                var accessToken = ExtractBearerToken(authorization);
                if (string.IsNullOrEmpty(accessToken))
                {
                    return Unauthorized(new { error = "invalid_token", message = "Valid access token required" });
                }

                var result = await _investecService.GetAccountsAsync(accessToken);

                if (!result.Success)
                {
                    return StatusCode(500, new { error = "accounts_fetch_failed", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching Investec accounts");
                return StatusCode(500, new { error = "internal_error", message = "Failed to fetch accounts" });
            }
        }

        /// <summary>
        /// Get account balance
        /// </summary>
        [HttpGet("accounts/{accountId}/balance")]
        [ProducesResponseType(typeof(InvestecBalanceResult), 200)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetAccountBalance(
            string accountId,
            [FromHeader(Name = "Authorization")] string authorization)
        {
            try
            {
                var accessToken = ExtractBearerToken(authorization);
                if (string.IsNullOrEmpty(accessToken))
                {
                    return Unauthorized(new { error = "invalid_token", message = "Valid access token required" });
                }

                var result = await _investecService.GetAccountBalanceAsync(accessToken, accountId);

                if (!result.Success)
                {
                    return StatusCode(500, new { error = "balance_fetch_failed", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching Investec account balance");
                return StatusCode(500, new { error = "internal_error", message = "Failed to fetch balance" });
            }
        }

        /// <summary>
        /// Get account transactions
        /// </summary>
        [HttpGet("accounts/{accountId}/transactions")]
        [ProducesResponseType(typeof(InvestecTransactionsResult), 200)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetTransactions(
            string accountId,
            [FromQuery] DateTime? fromDate,
            [FromQuery] DateTime? toDate,
            [FromHeader(Name = "Authorization")] string authorization)
        {
            try
            {
                var accessToken = ExtractBearerToken(authorization);
                if (string.IsNullOrEmpty(accessToken))
                {
                    return Unauthorized(new { error = "invalid_token", message = "Valid access token required" });
                }

                var from = fromDate ?? DateTime.UtcNow.AddDays(-30);
                var to = toDate ?? DateTime.UtcNow;

                var result = await _investecService.GetTransactionsAsync(accessToken, accountId, from, to);

                if (!result.Success)
                {
                    return StatusCode(500, new { error = "transactions_fetch_failed", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching Investec transactions");
                return StatusCode(500, new { error = "internal_error", message = "Failed to fetch transactions" });
            }
        }

        /// <summary>
        /// Initiate a payment
        /// </summary>
        [HttpPost("payments")]
        [ProducesResponseType(typeof(InvestecPaymentResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> InitiatePayment([FromBody] InvestecPaymentRequest request)
        {
            try
            {
                _logger.LogInformation("Investec payment initiation request received. Amount: {Amount} {Currency}",
                    request.Amount, request.Currency);

                if (string.IsNullOrWhiteSpace(request.AccessToken))
                {
                    return Unauthorized(new { error = "invalid_token", message = "Valid access token required" });
                }

                if (request.Amount <= 0)
                {
                    return BadRequest(new { error = "invalid_amount", message = "Amount must be greater than zero" });
                }

                if (string.IsNullOrWhiteSpace(request.SourceAccountId))
                {
                    return BadRequest(new { error = "source_account_required", message = "Source account ID is required" });
                }

                var result = await _investecService.InitiatePaymentAsync(request);

                if (!result.Success)
                {
                    return StatusCode(500, new { error = "payment_failed", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error initiating Investec payment");
                return StatusCode(500, new { error = "internal_error", message = "Payment initiation failed" });
            }
        }

        /// <summary>
        /// Get payment status
        /// </summary>
        [HttpGet("payments/{paymentId}/status")]
        [ProducesResponseType(typeof(InvestecPaymentStatusResult), 200)]
        [ProducesResponseType(401)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetPaymentStatus(
            string paymentId,
            [FromHeader(Name = "Authorization")] string authorization)
        {
            try
            {
                var accessToken = ExtractBearerToken(authorization);
                if (string.IsNullOrEmpty(accessToken))
                {
                    return Unauthorized(new { error = "invalid_token", message = "Valid access token required" });
                }

                var result = await _investecService.GetPaymentStatusAsync(accessToken, paymentId);

                if (!result.Success)
                {
                    return NotFound(new { error = "payment_not_found", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Investec payment status");
                return StatusCode(500, new { error = "internal_error", message = "Failed to get payment status" });
            }
        }

        #endregion

        #region Onboarding Endpoints

        /// <summary>
        /// Start Investec Open Banking onboarding process
        /// </summary>
        [HttpPost("onboarding/start")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(InvestecOnboardingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> StartOnboarding([FromBody] InvestecOnboardingRequest request)
        {
            try
            {
                _logger.LogInformation("Investec onboarding request received for {EntityName}", request.EntityName);

                if (string.IsNullOrWhiteSpace(request.EntityName))
                {
                    return BadRequest(new { error = "entity_name_required", message = "Entity name is required" });
                }

                if (string.IsNullOrWhiteSpace(request.Email))
                {
                    return BadRequest(new { error = "email_required", message = "Email is required" });
                }

                var result = await _investecService.StartOnboardingAsync(request);

                if (!result.Success)
                {
                    return StatusCode(500, new { error = "onboarding_failed", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error starting Investec onboarding");
                return StatusCode(500, new { error = "internal_error", message = "Onboarding initiation failed" });
            }
        }

        /// <summary>
        /// Submit documents for onboarding
        /// </summary>
        [HttpPost("onboarding/{onboardingId}/documents")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(InvestecOnboardingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> SubmitDocuments(
            string onboardingId,
            [FromBody] List<InvestecDocument> documents)
        {
            try
            {
                _logger.LogInformation("Document submission for onboarding {OnboardingId}", onboardingId);

                if (documents == null || documents.Count == 0)
                {
                    return BadRequest(new { error = "documents_required", message = "At least one document is required" });
                }

                var result = await _investecService.SubmitDocumentsAsync(onboardingId, documents);

                if (!result.Success)
                {
                    return StatusCode(500, new { error = "document_submission_failed", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error submitting documents for onboarding");
                return StatusCode(500, new { error = "internal_error", message = "Document submission failed" });
            }
        }

        /// <summary>
        /// Get onboarding status
        /// </summary>
        [HttpGet("onboarding/{onboardingId}/status")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(InvestecOnboardingStatusResult), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetOnboardingStatus(string onboardingId)
        {
            try
            {
                var result = await _investecService.GetOnboardingStatusAsync(onboardingId);

                if (!result.Success)
                {
                    return NotFound(new { error = "onboarding_not_found", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting onboarding status");
                return StatusCode(500, new { error = "internal_error", message = "Failed to get onboarding status" });
            }
        }

        /// <summary>
        /// Activate account after successful onboarding
        /// </summary>
        [HttpPost("onboarding/{onboardingId}/activate")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(InvestecAccountActivationResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ActivateAccount(string onboardingId)
        {
            try
            {
                _logger.LogInformation("Account activation request for onboarding {OnboardingId}", onboardingId);

                var result = await _investecService.ActivateAccountAsync(onboardingId);

                if (!result.Success)
                {
                    return StatusCode(500, new { error = "activation_failed", message = result.Error });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error activating account");
                return StatusCode(500, new { error = "internal_error", message = "Account activation failed" });
            }
        }

        #endregion

        #region LICK Authentication Endpoints

        /// <summary>
        /// Authenticate with all LICK variants
        /// Supports: any, uv, omni-view, omega-celestial, omega-ultra-sovereign-universal,
        /// omega-celestial-sovereign-quantum, omega-ultra-prime-infinity+++, primeval-grandmaster,
        /// genesis, celestial-sovereign-quantum, totality-imax-global-audit
        /// </summary>
        }
public class LickValidationRequest
    {
        public string Payload { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string? Variant { get; set; }
    }

    public class UVBroadcastRequest
    {
        public string Operation { get; set; } = string.Empty;
        public Dictionary<string, object>? Data { get; set; }
    }
}
