using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class SniffSniffController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly global::Common.Fabric.Services.IAnomalyDetectionService _anomalyDetection;
        private readonly ILogger<SniffSniffController> _logger;

        public SniffSniffController(ILogger<SniffSniffController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            global::Common.Fabric.Services.IAnomalyDetectionService anomalyDetection)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _anomalyDetection = anomalyDetection;
            _logger = logger;
        }
        /// <summary>
        /// Scan.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("scan")]
        public async Task<IActionResult> Scan([FromBody] SniffScanRequest request, CancellationToken ct = default)
        {
            var subject = string.IsNullOrWhiteSpace(request.TransactionId) ? request.KoreId : request.TransactionId;
            if (string.IsNullOrWhiteSpace(subject))
            {
                return BadRequest(new { success = false, error = "SCAN_SUBJECT_REQUIRED", message = "transactionId or koreId is required; no integrity verdict is issued without a subject." });
            }

            var detection = await _anomalyDetection.DetectAnomaliesAsync(new global::Common.Fabric.Services.AnomalyDetectionRequest
            {
                KoreId = subject!,
                EntityType = "TRANSACTION",
                Features = request.Features ?? new System.Collections.Generic.Dictionary<string, object>(),
                HistoricalData = request.HistoricalData ?? new System.Collections.Generic.List<global::Common.Fabric.Services.HistoricalDataPoint>(),
                DetectionMode = request.Level >= 2 ? "DEEP" : "REALTIME"
            }, ct);

            return Ok(new
            {
                success = true,
                transactionId = request.TransactionId,
                koreId = request.KoreId,
                scanLevel = request.Level > 0 ? request.Level : 1,
                anomalous = detection.IsAnomaly,
                anomalyScore = detection.AnomalyScore,
                anomalyType = detection.AnomalyType,
                anomalyReasons = detection.AnomalyReasons,
                confidence = detection.Confidence,
                recommendation = detection.Recommendation,
                featureDeviations = detection.FeatureDeviations,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Deep Scan.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("scan/deep")]
        public async Task<IActionResult> DeepScan([FromBody] SniffDeepScanRequest request, CancellationToken ct = default)
        {
            var subject = string.IsNullOrWhiteSpace(request.TransactionId) ? request.KoreId : request.TransactionId;
            if (string.IsNullOrWhiteSpace(subject))
            {
                return BadRequest(new { success = false, error = "SCAN_SUBJECT_REQUIRED", message = "transactionId or koreId is required; no integrity verdict is issued without a subject." });
            }

            var detection = await _anomalyDetection.DetectAnomaliesAsync(new global::Common.Fabric.Services.AnomalyDetectionRequest
            {
                KoreId = subject!,
                EntityType = "TRANSACTION",
                Features = request.Features ?? new System.Collections.Generic.Dictionary<string, object>(),
                HistoricalData = request.HistoricalData ?? new System.Collections.Generic.List<global::Common.Fabric.Services.HistoricalDataPoint>(),
                DetectionMode = "DEEP"
            }, ct);

            return Ok(new
            {
                success = true,
                transactionId = request.TransactionId,
                koreId = request.KoreId,
                maxDepth = request.MaxDepth,
                anomalous = detection.IsAnomaly,
                anomalyScore = detection.AnomalyScore,
                anomalyType = detection.AnomalyType,
                anomalyReasons = detection.AnomalyReasons,
                confidence = detection.Confidence,
                recommendation = detection.Recommendation,
                featureDeviations = detection.FeatureDeviations,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Scan.
        /// </summary>
        /// <param name="scanId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("scan/{scanId}")]
        public IActionResult GetScan(string scanId)
        {
            // Scans are computed on demand; no scan-result store is wired, so history cannot be served.
            return StatusCode(501, new { success = false, error = "SCAN_HISTORY_NOT_AVAILABLE", scanId, message = "Scan results are not persisted. Re-run POST /scan or /scan/deep for a current verdict." });
        }
        /// <summary>
        /// List Scans.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("scans")]
        public IActionResult ListScans([FromQuery] string? transactionId, [FromQuery] int limit = 50)
        {
            return StatusCode(501, new { success = false, error = "SCAN_HISTORY_NOT_AVAILABLE", transactionId, limit, message = "Scan results are not persisted; an empty list would misrepresent scan coverage." });
        }
        /// <summary>
        /// Start Monitor.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("monitor")]
        public IActionResult StartMonitor([FromBody] SniffMonitorRequest request)
        {
            // No continuous-monitor engine is wired; reporting MONITORING would assert surveillance that is not running.
            return StatusCode(501, new { success = false, error = "MONITOR_ENGINE_NOT_WIRED", target = request.Target, message = "Continuous monitoring is not available. Use POST /scan for an on-demand verdict." });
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "SniffSniff", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, scansCompleted = 0, anomaliesFound = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SniffSniff-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SniffSniff", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SniffSniff",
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
                service = "SniffSniff",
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

    public class SniffScanRequest { public string? TransactionId { get; set; } public string? KoreId { get; set; } public int Level { get; set; } public System.Collections.Generic.Dictionary<string, object>? Features { get; set; } public System.Collections.Generic.List<global::Common.Fabric.Services.HistoricalDataPoint>? HistoricalData { get; set; } }
    public class SniffDeepScanRequest { public string? TransactionId { get; set; } public string? KoreId { get; set; } public int MaxDepth { get; set; } = 5; public System.Collections.Generic.Dictionary<string, object>? Features { get; set; } public System.Collections.Generic.List<global::Common.Fabric.Services.HistoricalDataPoint>? HistoricalData { get; set; } }
    public class SniffMonitorRequest { public string Target { get; set; } = string.Empty; public int IntervalSeconds { get; set; } 
    }
}
