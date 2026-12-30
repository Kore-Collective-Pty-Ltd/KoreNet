using System.Text.Json;
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/lick")]
    [Authorize]
    public partial class LickSealController : ControllerBase
    {
        private readonly ILogger<LickSealController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly global::Common.Fabric.Security.ILickKeyService _lickKeyService;
        private readonly IConfiguration _configuration;

        public LickSealController(ILogger<LickSealController> logger, IConfiguration configuration,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            global::Common.Fabric.Security.ILickKeyService lickKeyService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;
        _lickKeyService = lickKeyService;

            _logger = logger;
            _configuration = configuration;
        }
        /// <summary>
        /// Seal.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("seal")]
        public async Task<IActionResult> Seal([FromBody] LickSealRequest request, CancellationToken ct = default)
        {
            try
            {
                if (string.IsNullOrWhiteSpace(request.TransferId)
                    || string.IsNullOrWhiteSpace(request.KoreId)
                    || string.IsNullOrWhiteSpace(request.AnchorHash))
                {
                    return BadRequest(new { success = false, error = "transferId_koreId_and_anchorHash_required" });
                }

                _logger.LogInformation(
                    "LICK seal: TransferId={TransferId}, AnchorHash={AnchorHash}",
                    request.TransferId, request.AnchorHash);

                var signingPayload = CreateSealPayload(request);
                var signature = await _lickService.GenerateLickSignatureAsync(signingPayload, "lick-seal", ct);
                if (!signature.Success || string.IsNullOrWhiteSpace(signature.Signature) || string.IsNullOrWhiteSpace(signature.Timestamp))
                {
                    _logger.LogError("LICK seal generation failed for TransferId={TransferId}: {Error}", request.TransferId, signature.ErrorMessage);
                    return StatusCode(500, new { success = false, error = "seal_generation_failed" });
                }

                var sealId = $"SEAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}";

                return Ok(new
                {
                    success = true,
                    sealId,
                    transferId = request.TransferId,
                    koreId = request.KoreId,
                    anchorHash = request.AnchorHash,
                    lickSeal = signature.Signature,
                    sealAlgorithm = signature.SignatureAlgorithm,
                    sealedAt = signature.Timestamp,
                    status = "SEALED",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK seal failed for TransferId={TransferId}", request.TransferId);
                throw;
            }
        }
        /// <summary>
        /// Verify.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("seal/verify")]
        [HttpPost("verify-seal")]
        public async Task<IActionResult> VerifySeal([FromBody] LickSealVerifyRequest request, CancellationToken ct = default)
        {
            try
            {
                if (string.IsNullOrWhiteSpace(request.TransferId)
                    || string.IsNullOrWhiteSpace(request.KoreId)
                    || string.IsNullOrWhiteSpace(request.AnchorHash)
                    || string.IsNullOrWhiteSpace(request.LickSeal)
                    || string.IsNullOrWhiteSpace(request.SealedAt))
                {
                    return BadRequest(new { success = false, error = "complete_seal_evidence_required" });
                }

                var signingPayload = CreateSealPayload(request);
                var valid = await _lickKeyService.ValidateLickSignatureAsync(
                    signingPayload,
                    request.LickSeal,
                    request.SealedAt,
                    "lick-seal",
                    ct);

                return Ok(new
                {
                    success = true,
                    transferId = request.TransferId,
                    sealValid = valid,
                    verifiedAt = DateTime.UtcNow.ToString("O"),
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private static string CreateSealPayload(LickSealRequest request) => JsonSerializer.Serialize(new
        {
            transferId = request.TransferId,
            koreId = request.KoreId,
            anchorHash = request.AnchorHash,
            resyncHash = request.ResyncHash,
            amount = request.Amount,
            currency = request.Currency,
            beneficiary = request.Beneficiary,
            beneficiaryAccount = request.BeneficiaryAccount,
            autoApproval = request.AutoApproval
        });
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("seal/health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("seal/readiness")]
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
        [HttpGet("seal/metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "LickSeal",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "LickSeal-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("LickSeal", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "LickSeal",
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
                service = "LickSeal",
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

    public class LickSealRequest
    {
        public string TransferId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AnchorHash { get; set; } = string.Empty;
        public string ResyncHash { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public bool AutoApproval { get; set; }
    }

    public class LickSealVerifyRequest : LickSealRequest
    {
        public string LickSeal { get; set; } = string.Empty;
        public string SealedAt { get; set; } = string.Empty;
    }
}
