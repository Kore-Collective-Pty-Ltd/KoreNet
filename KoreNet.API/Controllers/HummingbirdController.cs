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
    public partial class HummingbirdController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<HummingbirdController> _logger;
        private readonly Hummingbird.Module.ITracingService _tracingService;

        public HummingbirdController(ILogger<HummingbirdController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            Hummingbird.Module.ITracingService tracingService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _tracingService = tracingService;
            _logger = logger;
        }
        /// <summary>
        /// Start Trace.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("trace")]
        public async Task<IActionResult> StartTrace([FromBody] HBTraceRequest request)
        {
            // W25: dispatched to the real Hummingbird.Module ITracingService.
            // Hops are produced only from the configured tracing endpoint
            // (HUMMINGBIRD_TRACING_ENDPOINT); unreachable upstream yields an
            // honest empty hop set, never fabricated trace evidence.
            var uetr = request.TransactionId ?? request.KoreId ?? string.Empty;
            if (string.IsNullOrWhiteSpace(uetr))
            {
                return BadRequest(new { success = false, error = "transactionId or koreId is required" });
            }
            var result = await _tracingService.ExecuteTraceAsync(new Hummingbird.Module.TraceRequest
            {
                Uetr = uetr,
                Level = request.Level > 0 ? request.Level : 1,
                Mode = "standard"
            });
            return Ok(new
            {
                success = true,
                traceId = result.Uetr,
                uetr = result.Uetr,
                level = result.Level,
                mode = result.Mode,
                totalHops = result.TotalHops,
                hops = result.Hops,
                status = result.Status,
                executedAt = result.ExecutedAt,
                processor = "Hummingbird.Module",
                evidenceClass = result.TotalHops > 0 ? "PROVIDER_EVIDENCE" : "NO_EVIDENCE",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Trace.
        /// </summary>
        /// <param name="traceId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("trace/{traceId}")]
        public async Task<IActionResult> GetTrace(string traceId)
        {
            // W25: reads the real Hummingbird.Module trace cache populated by
            // ExecuteTraceAsync; an unknown traceId returns an honest empty
            // hop set with NO_EVIDENCE, not fabricated hops.
            var hops = await _tracingService.GetTraceHopsAsync(traceId, 6);
            return Ok(new
            {
                success = true,
                traceId,
                totalHops = hops.Count,
                hops,
                status = hops.Count > 0 ? "COMPLETED" : "NO_EVIDENCE",
                processor = "Hummingbird.Module",
                evidenceClass = hops.Count > 0 ? "PROVIDER_EVIDENCE" : "NO_EVIDENCE",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Deep Trace.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("trace/deep")]
        public async Task<IActionResult> DeepTrace([FromBody] HBDeepTraceRequest request)
        {
            // W25: deep trace via Hummingbird.Module ITracingService at the
            // caller-requested depth (module clamps to its max level).
            var uetr = request.TransactionId ?? request.KoreId ?? string.Empty;
            if (string.IsNullOrWhiteSpace(uetr))
            {
                return BadRequest(new { success = false, error = "transactionId or koreId is required" });
            }
            var result = await _tracingService.ExecuteTraceAsync(new Hummingbird.Module.TraceRequest
            {
                Uetr = uetr,
                Level = request.MaxDepth > 0 ? request.MaxDepth : 5,
                Mode = "deep"
            });
            return Ok(new
            {
                success = true,
                traceId = result.Uetr,
                uetr = result.Uetr,
                level = result.Level,
                mode = result.Mode,
                totalHops = result.TotalHops,
                hops = result.Hops,
                status = result.Status,
                executedAt = result.ExecutedAt,
                processor = "Hummingbird.Module",
                evidenceClass = result.TotalHops > 0 ? "PROVIDER_EVIDENCE" : "NO_EVIDENCE",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// List Traces.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("traces")]
        public async Task<IActionResult> ListTraces([FromQuery] string? transactionId, [FromQuery] int limit = 50)
        {
            return Ok(new { success = true, traces = Array.Empty<object>(), totalCount = 0, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Downstream Trace.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("trace/downstream")]
        public async Task<IActionResult> DownstreamTrace([FromBody] HBTraceRequest request)
        {
            // W25: downstream-leg trace via Hummingbird.Module ITracingService
            // in "downstream" mode; hops come only from the configured
            // tracing endpoint — no fabricated ABASA/PASA/Ull delivery states.
            var uetr = request.TransactionId ?? request.KoreId ?? string.Empty;
            if (string.IsNullOrWhiteSpace(uetr))
            {
                return BadRequest(new { success = false, error = "transactionId or koreId is required" });
            }
            var result = await _tracingService.ExecuteTraceAsync(new Hummingbird.Module.TraceRequest
            {
                Uetr = uetr,
                Level = request.Level > 0 ? request.Level : 3,
                Mode = "downstream"
            });
            return Ok(new
            {
                success = true,
                traceId = result.Uetr,
                uetr = result.Uetr,
                level = result.Level,
                mode = result.Mode,
                totalHops = result.TotalHops,
                hops = result.Hops,
                status = result.Status,
                executedAt = result.ExecutedAt,
                processor = "Hummingbird.Module",
                evidenceClass = result.TotalHops > 0 ? "PROVIDER_EVIDENCE" : "NO_EVIDENCE",
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
        public IActionResult Metrics() => Ok(new { service = "Hummingbird", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, tracesCompleted = 0, anomaliesDetected = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Hummingbird-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Hummingbird", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Hummingbird",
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
                service = "Hummingbird",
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

    public class HBTraceRequest { public string? TransactionId { get; set; } public string? KoreId { get; set; } public int Level { get; set; } }
    public class HBDeepTraceRequest { public string? TransactionId { get; set; } public string? KoreId { get; set; } public int MaxDepth { get; set; } = 5; }
}
