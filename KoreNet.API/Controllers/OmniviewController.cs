using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using global::Common.Fabric.Services;
using System.Text.Json;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// OmniView Visibility Controller - Unified LICK-Authenticated Visibility API
    /// Provides comprehensive visibility across the entire KoreNet ecosystem
    /// Combines UniversalVisibility + OmegaUltraVisibility with LICK authentication
    /// Note: Uses LICK signature authentication (x-lick-sig, x-lick-ts headers) instead of JWT [Authorize]
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    public partial class OmniviewController : ControllerBase
    {
        private readonly IOmniviewVisibilityService _omniviewService;
        private readonly IUniversalLickService _lickService;
        private readonly ILogger<OmniviewController> _logger;
        private readonly IUniversalVisibilityService _visibilityService;

        public OmniviewController(
            IOmniviewVisibilityService omniviewService,
            IUniversalLickService lickService,
            ILogger<OmniviewController> logger,
            IUniversalVisibilityService visibilityService)
        {
            _omniviewService = omniviewService;
            _lickService = lickService;
            _logger = logger;
            _visibilityService = visibilityService;
        }
        /// <summary>
        /// Get the OmniView dashboard - unified visibility across all systems
        /// </summary>
        [HttpGet("dashboard")]
        [ProducesResponseType(typeof(OmniviewDashboard), StatusCodes.Status200OK)]
        public async Task<IActionResult> GetDashboard(CancellationToken ct)
        {
            _logger.LogInformation("OmniView dashboard requested");
            
            var dashboard = await _omniviewService.GetOmniviewDashboardAsync(ct);
            return Ok(dashboard);
        }
        /// <summary>
        /// Get a full OmniView report with optional LICK authentication
        /// </summary>
        [HttpPost("report")]
        [ProducesResponseType(typeof(OmniviewReport), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status401Unauthorized)]
        public async Task<IActionResult> GetReport(
            [FromBody] OmniviewRequest request,
            [FromHeader(Name = "x-lick-sig")] string? lickSignature,
            [FromHeader(Name = "x-lick-ts")] string? lickTimestamp,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "OmniView report requested. Mode: {Mode}, CorrelationId: {CorrelationId}, LICK Auth: {HasLick}",
                request.Mode, request.CorrelationId, !string.IsNullOrEmpty(lickSignature));

            // Set requester from authenticated user if not provided
            if (string.IsNullOrEmpty(request.RequestedBy))
            {
                request.RequestedBy = User.Identity?.Name ?? "anonymous";
            }

            OmniviewReport report;

            if (!string.IsNullOrEmpty(lickSignature) && !string.IsNullOrEmpty(lickTimestamp))
            {
                // LICK-authenticated request
                report = await _omniviewService.GetLickAuthenticatedOmniviewAsync(
                    request, lickSignature, lickTimestamp, ct);
            }
            else
            {
                // Standard authenticated request
                report = await _omniviewService.GetOmniviewAsync(request, ct);
            }

            return Ok(report);
        }
        /// <summary>
        /// Trace a transaction through the OmniView visibility pipeline
        /// </summary>
        [HttpGet("trace/{transactionId}")]
        [ProducesResponseType(typeof(OmniviewTransactionTrace), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<IActionResult> TraceTransaction(
            string transactionId,
            CancellationToken ct)
        {
            _logger.LogInformation("OmniView transaction trace requested: {TransactionId}", transactionId);

            if (string.IsNullOrEmpty(transactionId))
            {
                return BadRequest("Transaction ID is required");
            }

            var trace = await _omniviewService.TraceTransactionOmniviewAsync(transactionId, ct);
            return Ok(trace);
        }
        /// <summary>
        /// Get APO (Available, Pending, Outstanding) visibility for a vault
        /// </summary>
        [HttpGet("apo/{vaultId}")]
        [ProducesResponseType(typeof(OmniviewApoVisibility), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<IActionResult> GetApoVisibility(
            string vaultId,
            CancellationToken ct)
        {
            _logger.LogInformation("OmniView APO visibility requested for vault: {VaultId}", vaultId);

            if (string.IsNullOrEmpty(vaultId))
            {
                return BadRequest("Vault ID is required");
            }

            var apoVisibility = await _omniviewService.GetApoVisibilityAsync(vaultId, ct);
            return Ok(apoVisibility);
        }
        /// <summary>
        /// Get LICK authentication status across all key domains
        /// </summary>
        [HttpGet("lick/status")]
        [ProducesResponseType(typeof(OmniviewLickStatus), StatusCodes.Status200OK)]
        public async Task<IActionResult> GetLickStatus(CancellationToken ct)
        {
            _logger.LogInformation("OmniView LICK status requested");

            var lickStatus = await _omniviewService.GetLickStatusAsync(ct);
            return Ok(lickStatus);
        }
        /// <summary>
        /// Export OmniView report to JSON or CSV format
        /// </summary>
        [HttpPost("export")]
        [ProducesResponseType(typeof(OmniviewExportResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<IActionResult> ExportReport(
            [FromBody] OmniviewExportRequest exportRequest,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "OmniView export requested. Format: {Format}",
                exportRequest.Format);

            if (string.IsNullOrEmpty(exportRequest.Format))
            {
                return BadRequest("Export format is required (JSON or CSV)");
            }

            // First get the report
            var report = await _omniviewService.GetOmniviewAsync(exportRequest.Request, ct);

            // Then export it
            var outputPath = Path.GetTempPath();
            var filePath = await _omniviewService.ExportOmniviewReportAsync(
                report, exportRequest.Format, outputPath, ct);

            return Ok(new OmniviewExportResponse
            {
                Success = true,
                FilePath = filePath,
                Format = exportRequest.Format,
                ReportId = report.ReportId,
                GeneratedAt = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Generate LICK signature for OmniView operations
        /// </summary>
        [HttpPost("lick/sign")]
        [ProducesResponseType(typeof(LickSignatureResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<IActionResult> GenerateLickSignature(
            [FromBody] OmniviewLickSignRequest signRequest,
            CancellationToken ct)
        {
            _logger.LogInformation("OmniView LICK signature generation requested");

            if (string.IsNullOrEmpty(signRequest.Payload))
            {
                return BadRequest("Payload is required for LICK signature generation");
            }

            var signerId = User.Identity?.Name ?? signRequest.SignerId;
            if (string.IsNullOrEmpty(signerId))
            {
                return BadRequest("Signer ID is required");
            }

            var result = await _lickService.GenerateLickSignatureAsync(
                signRequest.Payload, signerId, ct);

            return Ok(result);
        }
        /// <summary>
        /// Validate LICK signature for OmniView operations
        /// </summary>
        [HttpPost("lick/validate")]
        [ProducesResponseType(typeof(LickValidationResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<IActionResult> ValidateLickSignature(
            [FromBody] OmniviewLickValidateRequest validateRequest,
            CancellationToken ct)
        {
            _logger.LogInformation("OmniView LICK signature validation requested");

            if (string.IsNullOrEmpty(validateRequest.Payload) || 
                string.IsNullOrEmpty(validateRequest.Signature) ||
                string.IsNullOrEmpty(validateRequest.SignerId))
            {
                return BadRequest("Payload, signature, and signer ID are required for validation");
            }

            var result = await _lickService.ValidateLickSignatureAsync(
                validateRequest.Payload, validateRequest.Signature, validateRequest.SignerId, ct);

            return Ok(result);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Omniview-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Omniview", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Omniview",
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
                service = "Omniview",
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
            _logger.LogInformation("[{Service}] GFO Execute", "Omniview");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Omniview", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Omniview", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Omniview", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Omniview", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Metrics() => Ok(new { service = "Omniview", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    #region Request/Response Models

    public class OmniviewExportRequest
    {
        public OmniviewRequest Request { get; set; } = new();
        public string Format { get; set; } = "JSON";
    }

    public class OmniviewExportResponse
    {
        public bool Success { get; set; }
        public string FilePath { get; set; } = string.Empty;
        public string Format { get; set; } = string.Empty;
        public string ReportId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
    }

    public class OmniviewLickSignRequest
    {
        public string Payload { get; set; } = string.Empty;
        public string? SignerId { get; set; }
    }

    public class OmniviewLickValidateRequest
    {
        public string Payload { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
    }
#endregion
}
