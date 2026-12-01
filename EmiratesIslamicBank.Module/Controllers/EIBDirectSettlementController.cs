using System;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Globalization;
using System.Security.Cryptography;
using System.Threading.Tasks;
using EmiratesIslamicBank.Module.Models;
using EmiratesIslamicBank.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace EmiratesIslamicBank.Module.Controllers
{
    /// <summary>
    /// Emirates Islamic Bank Direct Settlement Controller
    /// Provides endpoints for direct bank-to-bank settlements WITHOUT universal settlement
    /// </summary>
    [ApiController]
    [Authorize]
    [Route("api/v1/eib")]
    public class EIBDirectSettlementController : ControllerBase
    {
        private readonly ILogger<EIBDirectSettlementController> _logger;
        private readonly IEIBDirectSettlementService _settlementService;
        private readonly IEIBWebhookService _webhookService;
        private readonly IEIBIntegrationEvents _events;
        private readonly IEIBWebhookReplayStore _replay;

        public EIBDirectSettlementController(
            ILogger<EIBDirectSettlementController> logger,
            IEIBDirectSettlementService settlementService,
            IEIBWebhookService webhookService,
            IEIBIntegrationEvents events,
            IEIBWebhookReplayStore replay)
        {
            _logger = logger;
            _settlementService = settlementService;
            _webhookService = webhookService;
            _events = events;
            _replay = replay;
        }

        /// <summary>
        /// Execute a direct settlement through Emirates Islamic Bank
        /// This bypasses universal settlement and uses direct Flexcube/SWIFT integration
        /// </summary>
        [HttpPost("settlement/direct")]
        [Authorize(Roles = "settlement.execute")]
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
                throw;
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
                throw;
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
                throw;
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
                SwiftBic = EIBBankIdentity.SwiftBic,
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
        [AllowAnonymous]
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
                    await _events.RejectAsync("EIB_WEBHOOK_SIGNATURE_REJECTED", "vault");
                    _logger.LogWarning("EIB Webhook: Invalid signature");
                    return Unauthorized(new { error = "Invalid webhook signature" });
                }

                DateTimeOffset signedAt;
                if (long.TryParse(timestamp, NumberStyles.None, CultureInfo.InvariantCulture, out var seconds)
                    && seconds >= DateTimeOffset.MinValue.ToUnixTimeSeconds()
                    && seconds <= DateTimeOffset.MaxValue.ToUnixTimeSeconds())
                    signedAt = DateTimeOffset.FromUnixTimeSeconds(seconds);
                else if (!DateTimeOffset.TryParseExact(timestamp,
                    new[] { "yyyy-MM-dd'T'HH:mm:ss'Z'", "yyyy-MM-dd'T'HH:mm:ss.FFFFFFF'Z'", "yyyy-MM-dd'T'HH:mm:sszzz", "yyyy-MM-dd'T'HH:mm:ss.FFFFFFFzzz" },
                    CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out signedAt))
                {
                    await _events.RejectAsync("EIB_WEBHOOK_TIMESTAMP_INVALID", "vault");
                    return Unauthorized(new { error = "Invalid webhook timestamp" });
                }
                var now = DateTimeOffset.UtcNow;
                if (signedAt < now.AddMinutes(-5) || signedAt > now.AddSeconds(30))
                {
                    await _events.RejectAsync("EIB_WEBHOOK_TIMESTAMP_STALE", "vault");
                    return Unauthorized(new { error = "Expired webhook timestamp" });
                }

                // Parse payload
                EIBWebhookPayload? payload;
                try
                {
                    payload = JsonSerializer.Deserialize<EIBWebhookPayload>(
                        rawBody, new JsonSerializerOptions(JsonSerializerDefaults.Web));
                }
                catch (JsonException)
                {
                    await _events.RejectAsync("EIB_WEBHOOK_JSON_INVALID", "compliance");
                    _logger.LogWarning("EIB Webhook: Malformed JSON payload rejected");
                    return BadRequest(new { error = "Invalid webhook payload" });
                }
                if (payload == null || string.IsNullOrWhiteSpace(payload.EventType))
                {
                    await _events.RejectAsync("EIB_WEBHOOK_PAYLOAD_INVALID", "compliance");
                    return BadRequest(new { error = "Invalid webhook payload" });
                }
                var eventType = payload.EventType.ToLowerInvariant();
                if (eventType is not ("payment.completed" or "payment.failed" or "payment.pending"
                    or "payment.acknowledged" or "balance.updated")
                    || (eventType.StartsWith("payment.", StringComparison.Ordinal)
                        && string.IsNullOrWhiteSpace(payload.TransactionId))
                    || (eventType == "payment.completed"
                        && (string.IsNullOrWhiteSpace(payload.BankReference) || payload.Timestamp == default)))
                {
                    await _events.RejectAsync("EIB_WEBHOOK_EVENT_INVALID", "compliance");
                    return BadRequest(new { error = "Unsupported or incomplete webhook event" });
                }

                var digest = Convert.ToHexString(SHA256.HashData(
                    Encoding.UTF8.GetBytes(rawBody + timestamp)));
                if (!await _replay.TryConsumeAsync(digest, signedAt.AddMinutes(5).AddSeconds(30) - now))
                {
                    await _events.RejectAsync("EIB_WEBHOOK_REPLAY_REJECTED", "vault");
                    return Conflict(new { error = "Webhook already received" });
                }

                // Process webhook
                var success = await _webhookService.ProcessWebhookAsync(
                    payload, HttpContext.RequestAborted);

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
                if (ex is not EIBEventDeliveryException)
                    await _events.RejectAsync("EIB_WEBHOOK_PROCESSING_FAILED", "infrastructure");
                _logger.LogError("EIB Webhook: Error processing webhook; details redacted");
                throw;
            }
        }

        /// <summary>
        /// Health check endpoint
        /// </summary>
        [HttpGet("health")]
        [HttpGet("/readyz")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(503)]
        public IActionResult Health()
        {
            var configured = _settlementService.IsConfigured
                && _webhookService.IsConfigured && _events.IsConfigured && _replay.IsConfigured;
            return StatusCode(configured ? 200 : 503, new
            {
                status = configured ? "configured" : "unconfigured",
                service = "EmiratesIslamicBank.Module",
                version = "1.0.0",
                timestamp = DateTime.UtcNow,
                bankAuthenticationChecked = false,
                configuration = new
                {
                    bankApis = _settlementService.IsConfigured,
                    webhookSigning = _webhookService.IsConfigured,
                    errorPublisher = _events.IsConfigured,
                    webhookReplayStore = _replay.IsConfigured
                },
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
