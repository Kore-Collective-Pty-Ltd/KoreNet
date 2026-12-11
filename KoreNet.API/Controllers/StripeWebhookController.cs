using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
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
    // Buffers the body before model binding so the unsigned Benjii callback
    // endpoints can verify HMAC over the raw request body.
    [EnableRequestBodyBuffering]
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
                return Unauthorized(new { error = "missing_signature" });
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
            // Fail closed: unsigned/invalidly-signed calls never reach processing.
            if (!await _stripeWebhookService.ValidateWebhookSignatureAsync(payload, signature))
            {
                _logger.LogWarning("Invalid Stripe webhook signature");
                return Unauthorized(new { error = "invalid_signature" });
            }
            try
            {
                var webhookSecret = await _stripeWebhookService.ResolveWebhookSecretAsync();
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
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this, "stripehook");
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
            // TODO(owner): unsigned test webhook endpoint — accepts arbitrary
            // anonymous POSTs (echo only, no side effects). Restrict or remove
            // in production, or gate behind the same Benjii signature scheme.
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
        /// Shared-secret HMAC verification for the unsigned Benjii callback
        /// endpoints (no provider-documented scheme — see
        /// docs/SERVICE-AUTH-CONTRACT-PROPOSAL-2026-11-25.md). When a secret is
        /// configured the X-Webhook-Signature / X-Webhook-Timestamp headers are
        /// mandatory and verified over the raw body; when NO secret is
        /// configured the request proceeds (legacy behaviour) with a warning —
        /// TODO(owner): configure Benjii:WebhookSecret / BENJII_WEBHOOK_SECRET
        /// to fail closed.
        /// </summary>
        private async Task<IActionResult?> VerifyBenjiiWebhookSignatureAsync(string endpoint)
        {
            // Resolution: endpoint-specific env -> generic env -> endpoint-specific
            // config -> generic config -> Key Vault BENJII-WEBHOOK-SECRET.
            var secret = Environment.GetEnvironmentVariable($"BENJII_{endpoint.ToUpperInvariant()}_WEBHOOK_SECRET")
                      ?? Environment.GetEnvironmentVariable("BENJII_WEBHOOK_SECRET")
                      ?? _configuration[$"Benjii:{endpoint}:WebhookSecret"]
                      ?? _configuration["Benjii:WebhookSecret"]
                      ?? await KoreNet.API.Auth.WebhookSecretResolver.ResolveAsync(
                          null, null, "BENJII-WEBHOOK-SECRET", _configuration, _logger);

            var (outcome, _) = await WebhookSignatureVerifier.VerifyAsync(Request, secret);
            switch (outcome)
            {
                case WebhookSignatureVerifier.VerifyOutcome.Valid:
                case WebhookSignatureVerifier.VerifyOutcome.SecretNotConfigured:
                    if (outcome == WebhookSignatureVerifier.VerifyOutcome.SecretNotConfigured)
                    {
                        // TODO(owner): unsigned webhook — no Benjii webhook secret configured.
                        _logger.LogWarning(
                            "Benjii {Endpoint} webhook accepted WITHOUT signature verification: no Benjii:WebhookSecret / BENJII_WEBHOOK_SECRET configured",
                            endpoint);
                    }
                    return null;
                case WebhookSignatureVerifier.VerifyOutcome.MissingSignature:
                case WebhookSignatureVerifier.VerifyOutcome.MissingTimestamp:
                    _logger.LogWarning("Benjii {Endpoint} webhook rejected: missing signature/timestamp headers", endpoint);
                    return Unauthorized(new { error = "missing_signature" });
                case WebhookSignatureVerifier.VerifyOutcome.BadTimestamp:
                case WebhookSignatureVerifier.VerifyOutcome.StaleTimestamp:
                    _logger.LogWarning("Benjii {Endpoint} webhook rejected: invalid/stale timestamp", endpoint);
                    return Unauthorized(new { error = "invalid_timestamp" });
                default:
                    _logger.LogWarning("Benjii {Endpoint} webhook rejected: signature mismatch", endpoint);
                    return Unauthorized(new { error = "invalid_signature" });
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
            var authResult = await VerifyBenjiiWebhookSignatureAsync("Ledger");
            if (authResult != null) return authResult;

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
            var authResult = await VerifyBenjiiWebhookSignatureAsync("Bank");
            if (authResult != null) return authResult;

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
            var authResult = await VerifyBenjiiWebhookSignatureAsync("Signature");
            if (authResult != null) return authResult;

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
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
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
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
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
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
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
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}
}
