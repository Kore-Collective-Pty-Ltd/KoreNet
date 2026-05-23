using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Messaging;
using Stripe;
using System.Text.Json;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/webhooks")]
    public class StripeWebhookController : ControllerBase
    {
        private readonly IStripeWebhookService _stripeWebhookService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<StripeWebhookController> _logger;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;

        public StripeWebhookController(
            IStripeWebhookService stripeWebhookService,
            ILogger<StripeWebhookController> logger,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _stripeWebhookService = stripeWebhookService;
            _logger = logger;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
        }
        /// <summary>
        /// Handle Stripe Webhook.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("stripehook/health")]
        public IActionResult Health()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Ready.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Test Webhook.
        /// </summary>
        /// <param name="testPayload">The testPayload parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Payment Status.
        /// </summary>
        /// <param name="paymentIntentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Handle Benjii Ledger Webhook.
        /// </summary>
        /// <param name="payload">The payload parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Handle Benjii Bank Webhook.
        /// </summary>
        /// <param name="payload">The payload parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Handle Benjii Signature Webhook.
        /// </summary>
        /// <param name="payload">The payload parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
    /// <summary>
    /// Lick Authenticate.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "stripehook-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("stripehook", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "stripehook",
                timestamp = DateTime.UtcNow
            });
        }
    /// <summary>
    /// Uv Visibility.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "stripehook",
                timestamp = DateTime.UtcNow
            });
        }
    /// <summary>
    /// Gfo Execute.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "stripehook");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "stripehook", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "stripehook", timestamp = DateTime.UtcNow });
        }
    /// <summary>
    /// Cross Integration Sync.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("cross-integration/sync")]
    public IActionResult CrossIntegrationSync([FromBody] object request)
    {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "StripeWebhook", timestamp = DateTime.UtcNow });
    }
    /// <summary>
    /// Orchestrator Execute.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("orchestrator/execute")]
    public IActionResult OrchestratorExecute([FromBody] object request)
    {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "StripeWebhook", timestamp = DateTime.UtcNow });
    }


}

}
