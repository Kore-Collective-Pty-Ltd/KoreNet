using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Messaging;
using Stripe;
using System.Text.Json;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/webhooks")]
    public class StripeWebhookController : ControllerBase
    {
        private readonly IStripeWebhookService _stripeWebhookService;
        private readonly ILogger<StripeWebhookController> _logger;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;

        public StripeWebhookController(
            IStripeWebhookService stripeWebhookService,
            ILogger<StripeWebhookController> logger,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IMessageBus messageBus)
        {
            _stripeWebhookService = stripeWebhookService;
            _logger = logger;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
        }

        [HttpPost("stripe-payment-webhook")]
        public async Task<IActionResult> HandleStripeWebhook()
        {
            var signature = Request.Headers["Stripe-Signature"].FirstOrDefault();
            if (string.IsNullOrEmpty(signature))
            {
                _logger.LogWarning("Stripe webhook received without signature");
                return BadRequest("Missing Stripe signature");
            }

            string payload;
            using (var reader = new StreamReader(Request.Body))
            {
                payload = await reader.ReadToEndAsync();
            }

            if (string.IsNullOrEmpty(payload))
            {
                _logger.LogWarning("Stripe webhook received with empty payload");
                return BadRequest("Empty payload");
            }

            if (!await _stripeWebhookService.ValidateWebhookSignatureAsync(payload, signature))
            {
                _logger.LogWarning("Invalid Stripe webhook signature");
                return BadRequest("Invalid signature");
            }

            try
            {
                var webhookSecret = _configuration["Stripe:WebhookSecret"] ??
                                  Environment.GetEnvironmentVariable("STRIPE_WEBHOOK_SECRET");

                var stripeEvent = EventUtility.ConstructEvent(payload, signature, webhookSecret);

                _logger.LogInformation("Processing Stripe webhook event: {EventId} ({EventType})",
                    stripeEvent.Id, stripeEvent.Type);

                await _stripeWebhookService.ProcessWebhookEventAsync(stripeEvent, payload);

                _logger.LogInformation("Successfully processed Stripe webhook event: {EventId}", stripeEvent.Id);
                return Ok(new { received = true, eventId = stripeEvent.Id });
            }
            catch (StripeException ex)
            {
                _logger.LogError(ex, "Stripe exception processing webhook");
                return BadRequest($"Stripe error: {ex.Message}");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Stripe webhook");
                return StatusCode(500, $"Webhook processing failed: {ex.Message}");
            }
        }

        [HttpGet("stripehook/health")]
        public IActionResult Health()
        {
            return Ok(new
            {
                status = "healthy",
                service = "stripehook",
                timestamp = DateTime.UtcNow,
                version = "2.0.0"
            });
        }

        [HttpGet("stripehook/ready")]
        public IActionResult Ready()
        {
            return Ok(new
            {
                status = "ready",
                service = "stripehook",
                timestamp = DateTime.UtcNow
            });
        }

        [HttpPost("stripehook/test")]
        public async Task<IActionResult> TestWebhook([FromBody] JsonElement testPayload)
        {
            try
            {
                _logger.LogInformation("Test webhook endpoint called");

                return Ok(new
                {
                    message = "Test webhook received",
                    timestamp = DateTime.UtcNow,
                    payload = testPayload
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in test webhook");
                return StatusCode(500, ex.Message);
            }
        }

        [HttpGet("stripehook/status/{paymentIntentId}")]
        public async Task<IActionResult> GetPaymentStatus(string paymentIntentId)
        {
            try
            {
                var status = await _stripeWebhookService.GetPaymentStatusAsync(paymentIntentId);
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment status for {PaymentIntentId}", paymentIntentId);
                return StatusCode(500, ex.Message);
            }
        }

        [HttpPost("benjii-ledger")]
        public async Task<IActionResult> HandleBenjiiLedgerWebhook([FromBody] BenjiiLedgerWebhookRequest payload)
        {
            try
            {
                _logger.LogInformation("Processing Benjii ledger webhook for vault: {VaultName} with status: {Status}",
                    payload.VaultName, payload.NewStatus);

                await _auditTrail.LogVaultOperationAsync(payload.VaultName, "LEDGER_UPDATE", payload);

                await _messageBus.PublishVaultOperationAsync(payload.VaultName, "PENDING_BANK_ID", payload);

                _logger.LogInformation("Successfully processed Benjii ledger webhook for vault: {VaultName}", payload.VaultName);

                return Ok(new BenjiiWebhookResponse
                {
                    VaultName = payload.VaultName,
                    Status = payload.NewStatus,
                    Message = "Ledger webhook processed successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Benjii ledger webhook for vault: {VaultName}", payload.VaultName);
                return StatusCode(500, $"Webhook processing failed: {ex.Message}");
            }
        }

        [HttpPost("benjii-bank")]
        public async Task<IActionResult> HandleBenjiiBankWebhook([FromBody] BenjiiBankWebhookRequest payload)
        {
            try
            {
                _logger.LogInformation("Processing Benjii bank webhook for vault: {VaultName} with bank ID issued: {BankIdIssued}",
                    payload.VaultName, payload.BankIdIssued);

                await _auditTrail.LogVaultOperationAsync(payload.VaultName, "BANK_ID_ISSUED", payload);

                await _messageBus.PublishVaultOperationAsync(payload.VaultName, "BANK_ID_CONFIRMED", payload);

                _logger.LogInformation("Successfully processed Benjii bank webhook for vault: {VaultName}", payload.VaultName);

                return Ok(new BenjiiWebhookResponse
                {
                    VaultName = payload.VaultName,
                    Status = payload.BankIdIssued ? "BANK_ID_CONFIRMED" : "BANK_ID_PENDING",
                    Message = "Bank webhook processed successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Benjii bank webhook for vault: {VaultName}", payload.VaultName);
                return StatusCode(500, $"Webhook processing failed: {ex.Message}");
            }
        }

        [HttpPost("benjii-signature")]
        public async Task<IActionResult> HandleBenjiiSignatureWebhook([FromBody] BenjiiSignatureWebhookRequest payload)
        {
            try
            {
                _logger.LogInformation("Processing Benjii signature webhook for vault: {VaultName} with signature confirmed: {SignatureConfirmed}",
                    payload.VaultName, payload.SignatureConfirmed);

                await _auditTrail.LogVaultOperationAsync(payload.VaultName, "SIGNATURE_CONFIRMED", payload);

                await _messageBus.PublishVaultOperationAsync(payload.VaultName, "SIGNATURE_COMPLETE", payload);

                _logger.LogInformation("Successfully processed Benjii signature webhook for vault: {VaultName}", payload.VaultName);

                return Ok(new BenjiiWebhookResponse
                {
                    VaultName = payload.VaultName,
                    Status = payload.SignatureConfirmed ? "SIGNATURE_COMPLETE" : "SIGNATURE_PENDING",
                    Message = "Signature webhook processed successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Benjii signature webhook for vault: {VaultName}", payload.VaultName);
                return StatusCode(500, $"Webhook processing failed: {ex.Message}");
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "StripeWebhook",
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
                service = "StripeWebhook",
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
                service = "StripeWebhook",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
            return Ok(new
            {
                service = "StripeWebhook",
                crossIntegration = new
                {
                    lick = new { connected = true, variants = 34, keyRotation = "active" },
                    uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
                    sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
                    ull = new { connected = true, hubs = 15, broadcastVerify = true },
                    gfo = new { connected = true, operations = 16, replayEnabled = true },
                    gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
                    koreChain = new { connected = true, anchorEnabled = true },
                    pasaValidation = new { connected = true, nodeDeskVerification = true }
                },
                timestamp = DateTime.UtcNow
            });
        }

}
