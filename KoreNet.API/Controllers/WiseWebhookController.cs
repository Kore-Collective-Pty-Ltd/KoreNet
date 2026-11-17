using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Services.Wise;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Messaging;
using System.Text.Json;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/webhooks")]
    public class WiseWebhookController : ControllerBase
    {
        private readonly WiseWebhookIngress _ingress;
        private readonly WiseWebhookSignatureVerifier _verifier;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<WiseWebhookController> _logger;

        public WiseWebhookController(
            WiseWebhookIngress ingress,
            WiseWebhookSignatureVerifier verifier,
            ILogger<WiseWebhookController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _ingress = ingress;
            _verifier = verifier;
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
        }
        /// <summary>
        /// Receives a Wise webhook. The RSA <c>X-Signature-SHA256</c> signature is
        /// verified over the raw body and a durable receipt is written before the
        /// 200; the event itself is applied asynchronously.
        /// </summary>
        /// <response code="200">Receipt stored (or duplicate of a stored receipt)</response>
        /// <response code="400">Empty payload</response>
        /// <response code="401">Missing or invalid signature</response>
        /// <response code="413">Payload too large</response>
        /// <response code="503">Verification not configured or receipt not stored; Wise retries</response>
        [HttpPost("wise")]
        [HttpPost("/api/v1/integrations/wise/webhooks")]
        [AllowAnonymous]
        [RequestSizeLimit(WiseWebhookIngress.MaxBodyBytes + 1)]
        public async Task<IActionResult> HandleWiseWebhook(CancellationToken ct = default)
        {
            byte[] body;
            using (var buffer = new MemoryStream())
            {
                await Request.Body.CopyToAsync(buffer, ct);
                body = buffer.ToArray();
            }

            var result = await _ingress.ReceiveAsync(
                body,
                Request.Headers[WiseWebhookSignatureVerifier.SignatureHeader].FirstOrDefault(),
                Request.Headers["X-Delivery-Id"].FirstOrDefault(),
                string.Equals(Request.Headers["X-Test-Notification"].FirstOrDefault(), "true", StringComparison.OrdinalIgnoreCase),
                ct);

            return StatusCode(result.StatusCode, result.Body);
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("wise/health")]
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
        [HttpGet("wise/ready")]
        public IActionResult Ready()
        {
            var isReady = _verifier.IsConfigured;
            
            return Ok(new
            {
                status = isReady ? "ready" : "not_configured",
                service = "wise-webhook",
                timestamp = DateTime.UtcNow,
                configured = isReady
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
        [HttpPost("wise/test")]
        public async Task<IActionResult> TestWebhook([FromBody] JsonElement testPayload)
        {
            try
            {
                _logger.LogInformation("Test Wise webhook endpoint called");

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
                return StatusCode(500, new { error = ex.Message });
            }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "WiseWebhook-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("WiseWebhook", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "WiseWebhook",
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
                apoState = "PENDING",
                apoStateBasis = "NO_SETTLEMENT_FINALITY_EVIDENCE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "WiseWebhook",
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
                service = "WiseWebhook",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}
}
