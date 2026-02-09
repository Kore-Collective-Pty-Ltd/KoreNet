using System;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using EmiratesIslamicBank.Module.Models;
using EmiratesIslamicBank.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace EmiratesIslamicBank.Module.Controllers
{
    /// <summary>
    /// Emirates Islamic Bank Direct Settlement Controller
    /// Provides endpoints for direct bank-to-bank settlements WITHOUT universal settlement
    /// </summary>
    [ApiController]
    [Route("api/v1/eib")]
    public class EIBDirectSettlementController : ControllerBase
    {
        private readonly ILogger<EIBDirectSettlementController> _logger;
        private readonly IEIBDirectSettlementService _settlementService;
        private readonly IEIBWebhookService _webhookService;

        public EIBDirectSettlementController(
            ILogger<EIBDirectSettlementController> logger,
            IEIBDirectSettlementService settlementService,
            IEIBWebhookService webhookService)
        {
            _logger = logger;
            _settlementService = settlementService;
            _webhookService = webhookService;
        }

        /// <summary>
        /// Execute a direct settlement through Emirates Islamic Bank
        /// This bypasses universal settlement and uses direct Flexcube/SWIFT integration
        /// </summary>
        [HttpPost("settlement/direct")]
        public async Task<IActionResult> ExecuteDirectSettlement([FromBody] EIBDirectSettlementRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "EIB API: Direct settlement request for {Amount} {Currency}",
                    request.Amount, request.Currency);

                var result = await _settlementService.ExecuteDirectSettlementAsync(request);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        transactionId = result.TransactionId,
                        bankReference = result.BankReference,
                        swiftReference = result.SwiftReference,
                        status = result.Status,
                        statusCode = result.StatusCode,
                        state = result.State.ToString(),
                        processedAt = result.ProcessedAt,
                        settledAt = result.SettledAt,
                        universalSettlementUsed = false,
                        message = "Direct settlement executed successfully"
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        transactionId = result.TransactionId,
                        status = result.Status,
                        statusCode = result.StatusCode,
                        state = result.State.ToString(),
                        error = result.ErrorMessage,
                        errorCode = result.ErrorCode
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EIB API: Direct settlement failed");
                return StatusCode(500, new
                {
                    success = false,
                    error = "Internal server error",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Get settlement status for a transaction
        /// </summary>
        [HttpGet("settlement/{transactionId}/status")]
        public async Task<IActionResult> GetSettlementStatus(string transactionId)
        {
            try
            {
                _logger.LogInformation("EIB API: Getting settlement status for {TransactionId}", transactionId);

                var result = await _settlementService.GetSettlementStatusAsync(transactionId);

                return Ok(new
                {
                    success = result.Success,
                    transactionId = result.TransactionId,
                    bankReference = result.BankReference,
                    status = result.Status,
                    statusCode = result.StatusCode,
                    state = result.State.ToString(),
                    processedAt = result.ProcessedAt,
                    settledAt = result.SettledAt,
                    universalSettlementUsed = false
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EIB API: Failed to get settlement status for {TransactionId}", transactionId);
                return StatusCode(500, new
                {
                    success = false,
                    error = "Internal server error",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Get vault configuration for Emirates Islamic Bank
        /// Shows that universal settlement is NOT enabled
        /// </summary>
        [HttpGet("vault/{vaultId}/config")]
        public async Task<IActionResult> GetVaultConfig(string vaultId)
        {
            try
            {
                _logger.LogInformation("EIB API: Getting vault config for {VaultId}", vaultId);

                var config = await _settlementService.GetVaultConfigAsync(vaultId);

                return Ok(new
                {
                    success = true,
                    vault = new
                    {
                        vaultId = config.VaultId,
                        accountNumber = config.AccountNumber,
                        iban = config.Iban,
                        swiftBic = config.SwiftBic,
                        branchCode = config.BranchCode,
                        cifNumber = config.CifNumber,
                        balance = config.Balance,
                        currency = config.Currency,
                        isActive = config.IsActive,
                        universalSettlementEnabled = config.UniversalSettlementEnabled, // false
                        directSettlementEnabled = config.DirectSettlementEnabled, // true
                        shariaCompliant = config.ShariaCompliant,
                        features = config.Features,
                        createdAt = config.CreatedAt,
                        lastSyncAt = config.LastSyncAt
                    },
                    message = "Emirates Islamic Bank does not support universal settlement - direct settlement only"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EIB API: Failed to get vault config for {VaultId}", vaultId);
                return StatusCode(500, new
                {
                    success = false,
                    error = "Internal server error",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Get bank installation configuration
        /// </summary>
        [HttpGet("install/config")]
        public IActionResult GetInstallConfig()
        {
            var config = new EIBInstallConfig
            {
                BankCode = "EIB",
                BankName = "Emirates Islamic Bank",
                SwiftBic = "MEABORUXXX",
                Country = "AE",
                CountryName = "United Arab Emirates",
                RegulatorCode = "CBUAE",
                RegulatorName = "Central Bank of the UAE",
                UniversalSettlementSupported = false, // Explicitly NOT supported
                DirectSettlementSupported = true,
                ShariaCompliant = true,
                SupportedCurrencies = new[] { "AED", "USD", "EUR", "GBP", "SAR" },
                SupportedTransferTypes = new[] { "DirectTransfer", "InternalTransfer", "SwiftMT103", "SwiftMT202", "UaeIps", "WpsPayment" }
            };

            return Ok(new
            {
                success = true,
                config = config,
                message = "Emirates Islamic Bank installation configuration - Universal Settlement NOT supported"
            });
        }

        /// <summary>
        /// Webhook endpoint for Emirates Islamic Bank settlement status updates
        /// </summary>
        [HttpPost("webhook")]
        public async Task<IActionResult> HandleWebhook()
        {
            try
            {
                // Read raw body for signature validation
                using var reader = new StreamReader(Request.Body, Encoding.UTF8);
                var rawBody = await reader.ReadToEndAsync();

                // Get signature headers
                var signature = Request.Headers["X-EIB-Signature"].ToString();
                var timestamp = Request.Headers["X-EIB-Timestamp"].ToString();

                // Validate signature
                if (!_webhookService.ValidateWebhookSignature(rawBody, signature, timestamp))
                {
                    _logger.LogWarning("EIB Webhook: Invalid signature");
                    return Unauthorized(new { error = "Invalid webhook signature" });
                }

                // Parse payload
                var payload = System.Text.Json.JsonSerializer.Deserialize<EIBWebhookPayload>(rawBody);
                if (payload == null)
                {
                    return BadRequest(new { error = "Invalid webhook payload" });
                }

                // Process webhook
                var success = await _webhookService.ProcessWebhookAsync(payload);

                if (success)
                {
                    return Ok(new { success = true, message = "Webhook processed successfully" });
                }
                else
                {
                    return StatusCode(500, new { success = false, error = "Webhook processing failed" });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EIB Webhook: Error processing webhook");
                return StatusCode(500, new
                {
                    success = false,
                    error = "Internal server error",
                    message = ex.Message
                });
            }
        }

        /// <summary>
        /// Health check endpoint
        /// </summary>
        [HttpGet("health")]
        public IActionResult Health()
        {
            return Ok(new
            {
                status = "healthy",
                service = "EmiratesIslamicBank.Module",
                version = "1.0.0",
                timestamp = DateTime.UtcNow,
                features = new
                {
                    universalSettlement = false,
                    directSettlement = true,
                    shariaCompliant = true
                }
            });
        }
    }
}
