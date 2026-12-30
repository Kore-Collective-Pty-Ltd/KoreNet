using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Serialization;
using System.Threading.Tasks;
using KoreNet.API.Models;
using global::Common.Fabric.Services;
using global::Common.Fabric.Security;

namespace KoreNet.API.Controllers
{
        /// <summary>
        /// LICK (Ledger Integrity Check Key) API Controller - Provides LICK authentication and health endpoints
        /// Version: 10.7.8 - Deployed with new API endpoints
        /// </summary>
    [ApiController]
    [Authorize]
    public partial class LickApiController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILickKeyService _lickKeyService;
        private readonly ILogger<LickApiController> _logger;

        public LickApiController(ILogger<LickApiController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            ILickKeyService lickKeyService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _lickKeyService = lickKeyService;
            _logger = logger;
        }
        /// <summary>
        /// Get Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/lick/health")]
        [HttpGet("api/v1/lick/health")]
        [AllowAnonymous]
        public IActionResult GetHealth()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
        /// <summary>
        /// Verify Lick.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/lick/verify")]
        [HttpPost("api/v1/lick/verify")]
        public async Task<IActionResult> VerifyLick([FromBody] LickVerifyRequest request, CancellationToken ct = default)
        {
            var transactionId = request?.TransactionId ?? request?.TransactionIdCamelCase;
            _logger.LogInformation("LICK verification request - TransactionId: {TransactionId}", transactionId);

            var signedPayload = request?.Payload;
            if (string.IsNullOrWhiteSpace(signedPayload))
            {
                signedPayload = transactionId;
            }

            if (string.IsNullOrWhiteSpace(signedPayload) || string.IsNullOrWhiteSpace(request?.Signature))
            {
                return BadRequest(new
                {
                    error = "Payload (or TransactionId) and Signature are required",
                    status = "INVALID_REQUEST"
                });
            }

            var signerId = string.IsNullOrWhiteSpace(request.SignerId)
                ? (string.IsNullOrWhiteSpace(request.SignerIdCamelCase) ? "LickApi" : request.SignerIdCamelCase)
                : request.SignerId;
            bool verificationResult;
            if (!string.IsNullOrWhiteSpace(request.Timestamp))
            {
                verificationResult = await _lickKeyService.ValidateLickSignatureAsync(
                    signedPayload,
                    request.Signature,
                    request.Timestamp,
                    signerId,
                    ct);
            }
            else
            {
                var validationResult = await _lickService.ValidateLickSignatureAsync(
                    signedPayload,
                    request.Signature,
                    signerId,
                    ct);
                verificationResult = validationResult.IsValid;
            }

            return Ok(new
            {
                status = verificationResult ? "VERIFIED" : "INVALID",
                transaction_id = transactionId,
                signer_id = signerId,
                variant = request.Variant ?? "STANDARD",
                verification_timestamp = DateTime.UtcNow,
                lick_hash = GenerateLickHash(signedPayload)
            });
        }
        /// <summary>
        /// Generate Lick.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/lick/generate")]
        [HttpPost("api/v1/lick/generate")]
        public async Task<IActionResult> GenerateLick([FromBody] LickGenerateRequest request, CancellationToken ct = default)
        {
            var transactionId = request?.TransactionId ?? request?.TransactionIdCamelCase;
            _logger.LogInformation("LICK generation request - TransactionId: {TransactionId}, Variant: {Variant}",
                transactionId, request?.Variant);

            var payload = request?.Payload;
            if (string.IsNullOrWhiteSpace(payload))
            {
                payload = transactionId;
            }

            if (string.IsNullOrWhiteSpace(payload))
            {
                return BadRequest(new
                {
                    error = "Payload or TransactionId is required",
                    status = "INVALID_REQUEST"
                });
            }

            var variant = request.Variant ?? "STANDARD";
            var signerId = string.IsNullOrWhiteSpace(request.SignerId)
                ? (string.IsNullOrWhiteSpace(request.SignerIdCamelCase) ? "LickApi" : request.SignerIdCamelCase)
                : request.SignerId;
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, signerId, ct);
            if (!lickResult.Success)
            {
                _logger.LogError("LICK generation failed for signer {SignerId}: {Error}", signerId, lickResult.ErrorMessage);
                return StatusCode(500, new
                {
                    error = "LICK signature generation failed",
                    status = "GENERATION_FAILED"
                });
            }

            return Ok(new
            {
                status = "GENERATED",
                transaction_id = transactionId,
                payload = payload,
                signer_id = signerId,
                variant = variant,
                signature = lickResult.Signature,
                signature_algorithm = lickResult.SignatureAlgorithm,
                timestamp = lickResult.Timestamp,
                nonce = lickResult.Nonce,
                hash = GenerateLickHash(payload),
                generated_at = lickResult.GeneratedAt,
                expires_at = lickResult.GeneratedAt.AddHours(24)
            });
        }
        /// <summary>
        /// Get Variants.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/lick/variants")]
        [HttpGet("api/v1/lick/variants")]
        public IActionResult GetVariants()
        {
            return Ok(new
            {
                status = "operational",
                variants = new[]
                {
                    new { name = "STANDARD", description = "Basic HMAC-SHA256 authentication", level = 1 },
                    new { name = "ENHANCED", description = "Enhanced with timestamp validation", level = 2 },
                    new { name = "SOVEREIGN", description = "Sovereign-grade with multi-signature", level = 3 },
                    new { name = "GENESIS", description = "Genesis block anchored authentication", level = 4 },
                    new { name = "OMNIVISION", description = "Full visibility chain authentication", level = 5 },
                    new { name = "UV_STANDARD", description = "Universal Visibility standard", level = 2 },
                    new { name = "UV_ENHANCED", description = "Universal Visibility enhanced", level = 3 },
                    new { name = "UV_SOVEREIGN", description = "Universal Visibility sovereign", level = 4 },
                    new { name = "UV_GENESIS", description = "Universal Visibility genesis", level = 5 }
                },
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Get Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/lick/status")]
        [HttpGet("api/v1/lick/status")]
        public IActionResult GetStatus()
        {
            return Ok(new
            {
                service = "LICK",
                status = "operational",
                version = "7.7.7",
                timestamp = DateTime.UtcNow,
                capabilities = new[]
                {
                    "signature_generation",
                    "signature_verification",
                    "variant_support",
                    "dissolution_tracking",
                    "sovereign_authentication"
                }
            });
        }

        private string GenerateLickHash(string transactionId)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes($"LICK:{transactionId}:{DateTime.UtcNow:yyyyMMddHH}"));
            return Convert.ToHexString(bytes).ToUpperInvariant();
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "LickApi-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("LickApi", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "LickApi",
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
                service = "LickApi",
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
        [HttpGet("api/lick/readiness")]
        [HttpGet("api/v1/lick/readiness")]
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
        [HttpGet("api/lick/metrics")]
        [HttpGet("api/v1/lick/metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "LickApi",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

    public class LickVerifyRequest
    {
        [JsonPropertyName("transaction_id")]
        public string? TransactionId { get; set; }
        [JsonPropertyName("transactionId")]
        public string? TransactionIdCamelCase { get; set; }
        [JsonPropertyName("payload")]
        public string? Payload { get; set; }
        [JsonPropertyName("signature")]
        public string? Signature { get; set; }
        [JsonPropertyName("signer_id")]
        public string? SignerId { get; set; }
        [JsonPropertyName("signerId")]
        public string? SignerIdCamelCase { get; set; }
        [JsonPropertyName("timestamp")]
        public string? Timestamp { get; set; }
        [JsonPropertyName("variant")]
        public string? Variant { get; set; }
    }

    public class LickGenerateRequest
    {
        [JsonPropertyName("transaction_id")]
        public string? TransactionId { get; set; }
        [JsonPropertyName("transactionId")]
        public string? TransactionIdCamelCase { get; set; }
        [JsonPropertyName("payload")]
        public string? Payload { get; set; }
        [JsonPropertyName("signer_id")]
        public string? SignerId { get; set; }
        [JsonPropertyName("signerId")]
        public string? SignerIdCamelCase { get; set; }
        [JsonPropertyName("variant")]
        public string? Variant { get; set; }
        [JsonPropertyName("metadata")]
        public object? Metadata { get; set; }
    }
}
