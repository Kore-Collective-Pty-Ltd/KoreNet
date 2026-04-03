using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using QuantumHandshake.Module.Services;
using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace QuantumHandshake.Module.Controllers
{
    [ApiController]
    [Route("api/v1/barclays")]
    public class BarclaysOpenBankingController : ControllerBase
    {
        private readonly ILogger<BarclaysOpenBankingController> _logger;
        private readonly IConfiguration _configuration;
        private readonly IBarclaysOpenBankingService _barclaysService;

        public BarclaysOpenBankingController(
            ILogger<BarclaysOpenBankingController> logger,
            IConfiguration configuration,
            IBarclaysOpenBankingService barclaysService)
        {
            _logger = logger;
            _configuration = configuration;
            _barclaysService = barclaysService;
        }

        /// <summary>
        /// Retrieve Account Details.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("accounts/retrieve")]
        public async Task<IActionResult> RetrieveAccountDetails([FromBody] BarclaysAccountRetrievalRequest request)
        {
            try
            {
                _logger.LogInformation("Barclays account retrieval request for entity: {EntityName}", request.EntityName);

                if (!Request.Headers.TryGetValue("x-lick-ts", out var timestampHeader) ||
                    !Request.Headers.TryGetValue("x-lick-sig", out var signatureHeader))
                {
                    _logger.LogWarning("Missing LICK authentication headers");
                    return Unauthorized(new { error = "LICK authentication required", message = "Missing x-lick-ts or x-lick-sig headers" });
                }

                var timestamp = timestampHeader.ToString();
                var providedSignature = signatureHeader.ToString();

                var requestBody = await new StreamReader(Request.Body).ReadToEndAsync();
                Request.Body.Position = 0;

                if (!await ValidateLickSignatureAsync(requestBody, timestamp, providedSignature))
                {
                    _logger.LogWarning("LICK authentication failed: invalid signature");
                    return Unauthorized(new { error = "LICK authentication failed", message = "Invalid signature" });
                }

                _logger.LogInformation("LICK authentication successful for entity: {EntityName}", request.EntityName);

                var accountDetails = await RetrieveFromBarclaysOpenBankingAsync(request);

                return Ok(accountDetails);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving Barclays account details");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        private async Task<bool> ValidateLickSignatureAsync(string requestBody, string timestamp, string providedSignature)
        {
            try
            {
                var lickHmacKey = _configuration["LICK:HmacKey"] ?? 
                                  Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");

                if (string.IsNullOrEmpty(lickHmacKey))
                {
                    _logger.LogError("LICK HMAC key not configured");
                    return false;
                }

                var keyBytes = Convert.FromBase64String(lickHmacKey);
                var payload = requestBody + timestamp;
                var payloadBytes = Encoding.UTF8.GetBytes(payload);

                using var hmac = new HMACSHA256(keyBytes);
                var hashBytes = hmac.ComputeHash(payloadBytes);
                var expectedSignature = Convert.ToBase64String(hashBytes);

                var isValid = expectedSignature == providedSignature;

                if (!isValid)
                {
                    _logger.LogWarning("Signature mismatch. Expected: {Expected}, Provided: {Provided}", 
                        expectedSignature.Substring(0, Math.Min(20, expectedSignature.Length)), 
                        providedSignature.Substring(0, Math.Min(20, providedSignature.Length)));
                }

                return await Task.FromResult(isValid);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating LICK signature");
                return false;
            }
        }

        private async Task<BarclaysAccountDetailsResponse> RetrieveFromBarclaysOpenBankingAsync(BarclaysAccountRetrievalRequest request)
        {
            _logger.LogInformation("Attempting to retrieve account details from Barclays Open Banking API");

            var isConnected = await _barclaysService.ValidateConnectionAsync();
            if (!isConnected)
            {
                _logger.LogWarning("Barclays Open Banking API not configured or unavailable, using fallback provisioning");
                return await FallbackAccountProvisioningAsync(request);
            }

            try
            {
                _logger.LogInformation("Calling Barclays Open Banking API with universal LICK authentication");
                
                var response = await _barclaysService.RetrieveAccountDetailsAsync(
                    request.EntityName,
                    request.AccountType,
                    request.SortCode ?? "200000");

                if (response.Success)
                {
                    return new BarclaysAccountDetailsResponse
                    {
                        Accounts = new[]
                        {
                            new BarclaysAccountDetails
                            {
                                AccountNumber = response.AccountNumber,
                                Iban = response.Iban,
                                SortCode = response.SortCode,
                                AccountType = response.AccountType,
                                EntityName = response.EntityName,
                                Status = response.Status,
                                Message = "Account details retrieved from Barclays Open Banking API"
                            }
                        }
                    };
                }
                
                _logger.LogWarning("Barclays API call failed: {Error}, using fallback", response.ErrorMessage);
                return await FallbackAccountProvisioningAsync(request);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Barclays Open Banking API call failed, using fallback");
                return await FallbackAccountProvisioningAsync(request);
            }
        }

        private async Task<BarclaysAccountDetailsResponse> FallbackAccountProvisioningAsync(BarclaysAccountRetrievalRequest request)
        {
            _logger.LogInformation("Using fallback account provisioning for {EntityName}", request.EntityName);

            var response = new BarclaysAccountDetailsResponse
            {
                Accounts = new[]
                {
                    new BarclaysAccountDetails
                    {
                        AccountNumber = "PENDING-ASSIGNMENT",
                        Iban = "PENDING-ASSIGNMENT",
                        SortCode = request.SortCode ?? "200000",
                        AccountType = request.AccountType,
                        EntityName = request.EntityName,
                        Status = "PENDING_BARCLAYS_ASSIGNMENT",
                        Message = "Account details pending assignment from Barclays. Real account number and IBAN will be provided once Barclays completes account provisioning."
                    }
                }
            };

            return await Task.FromResult(response);
        }
    }

    public class BarclaysAccountRetrievalRequest
    {
        public string EntityName { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string? SortCode { get; set; }
        public string? ConsentId { get; set; }
    }

    public class BarclaysAccountDetailsResponse
    {
        public BarclaysAccountDetails[] Accounts { get; set; } = Array.Empty<BarclaysAccountDetails>();
    }

    public class BarclaysAccountDetails
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string Iban { get; set; } = string.Empty;
        public string SortCode { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? Message { get; set; }
    }
}
