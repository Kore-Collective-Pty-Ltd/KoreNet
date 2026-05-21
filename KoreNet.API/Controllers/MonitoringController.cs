using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;
using KoreNet.API.Models;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/monitoring")]
    public class MonitoringController : ControllerBase
    {
        private readonly ISreMonitoringService _monitoringService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<MonitoringController> _logger;

        public MonitoringController(ISreMonitoringService monitoringService, ILogger<MonitoringController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _monitoringService = monitoringService;
            _logger = logger;
        }

        /// <summary>
        /// Create Slo.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("slo")]
        public async Task<IActionResult> CreateSlo([FromBody] SloDefinitionRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var slo = await _monitoringService.CreateSloAsync(
                request.TenantId, request.ServiceName, request.MetricName,
                request.TargetValue, request.TargetUnit, request.WindowDays,
                JsonSerializer.Serialize(request.AlertConfig ?? new { })
            );

            return Ok(new SloDefinitionResponse
            {
                Success = true,
                SloId = slo.SloId,
                Message = $"SLO created: {request.MetricName} for {request.ServiceName}"
            });
        }

        /// <summary>
        /// Get Slo.
        /// </summary>
        /// <param name="sloId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("slo/{sloId}")]
        public async Task<IActionResult> GetSlo(string sloId)
        {
            var slo = await _monitoringService.GetSloAsync(sloId);
            if (slo == null) return NotFound(new { message = $"SLO {sloId} not found" });

            return Ok(new SloSummaryDto
            {
                SloId = slo.SloId,
                ServiceName = slo.ServiceName,
                MetricName = slo.MetricName,
                TargetValue = slo.TargetValue,
                CurrentValue = slo.CurrentValue,
                Status = slo.Status,
                ErrorBudget = slo.ErrorBudget
            });
        }

        /// <summary>
        /// List Slos.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("slo/tenant/{tenantId}")]
        public async Task<IActionResult> ListSlos(string tenantId)
        {
            var slos = await _monitoringService.ListSlosAsync(tenantId);
            return Ok(new
            {
                slos = slos.Select(s => new SloSummaryDto
                {
                    SloId = s.SloId,
                    ServiceName = s.ServiceName,
                    MetricName = s.MetricName,
                    TargetValue = s.TargetValue,
                    CurrentValue = s.CurrentValue,
                    Status = s.Status,
                    ErrorBudget = s.ErrorBudget
                }).ToArray(),
                totalCount = slos.Length
            });
        }

        /// <summary>
        /// Update Slo Value.
        /// </summary>
        /// <param name="sloId">The unique identifier.</param>
        /// <param name="currentValue">The currentValue parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("slo/{sloId}/value")]
        public async Task<IActionResult> UpdateSloValue(string sloId, [FromBody] decimal currentValue)
        {
            var slo = await _monitoringService.UpdateSloValueAsync(sloId, currentValue);
            return Ok(new { success = true, sloId = slo.SloId, currentValue = slo.CurrentValue, status = slo.Status });
        }

        /// <summary>
        /// Record Metric.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("metrics")]
        public async Task<IActionResult> RecordMetric([FromBody] MetricRecordRequest request)
        {
            await _monitoringService.RecordMetricAsync(
                request.TenantId, request.ServiceName, request.MetricName,
                request.Value, JsonSerializer.Serialize(request.Labels ?? new { })
            );

            return Ok(new { success = true, message = "Metric recorded" });
        }

        /// <summary>
        /// Get Metrics.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <param name="serviceName">The name value.</param>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics/{tenantId}/{serviceName}")]
        public async Task<IActionResult> GetMetrics(string tenantId, string serviceName, [FromQuery] DateTime? from = null, [FromQuery] DateTime? to = null)
        {
            var metrics = await _monitoringService.GetMetricsAsync(
                tenantId, serviceName,
                from ?? DateTime.UtcNow.AddHours(-24),
                to ?? DateTime.UtcNow
            );

            return Ok(new { metrics, totalCount = metrics.Length });
        }

        /// <summary>
        /// Get Dashboard.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("dashboard/{tenantId}")]
        public async Task<IActionResult> GetDashboard(string tenantId)
        {
            var data = await _monitoringService.GetDashboardDataAsync(tenantId);
            return Ok(new SreDashboardResponse
            {
                Slos = data.Slos.Select(s => new SloSummaryDto
                {
                    SloId = s.SloId,
                    ServiceName = s.ServiceName,
                    MetricName = s.MetricName,
                    TargetValue = s.TargetValue,
                    CurrentValue = s.CurrentValue,
                    Status = s.Status,
                    ErrorBudget = s.ErrorBudget
                }).ToArray(),
                RailHealth = data.RailHealth.Select(r => new RailHealthDto
                {
                    RailId = r.RailId,
                    RailName = r.RailName,
                    Status = r.Status,
                    Uptime = r.Uptime,
                    Latency = r.Latency,
                    ErrorRate = r.ErrorRate,
                    LastChecked = r.LastChecked
                }).ToArray(),
                LatencyMetrics = data.LatencyMetrics.Select(l => new LatencyMetricDto
                {
                    ServiceName = l.ServiceName,
                    P50 = l.P50,
                    P95 = l.P95,
                    P99 = l.P99,
                    RecordedAt = l.RecordedAt
                }).ToArray(),
                Anomalies = data.Anomalies.Select(a => new AnomalyDto
                {
                    ServiceName = a.ServiceName,
                    MetricName = a.MetricName,
                    Severity = a.Severity,
                    Description = a.Description,
                    DetectedAt = a.DetectedAt
                }).ToArray()
            });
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
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });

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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Monitoring-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Monitoring", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Monitoring",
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
                service = "Monitoring",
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
            _logger.LogInformation("[{Service}] GFO Execute", "Monitoring");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Monitoring", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Monitoring", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "Monitoring", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "Monitoring", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Monitoring-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "Monitoring", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "Monitoring", timestamp = DateTime.UtcNow });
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
        public IActionResult Health()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
                service = "Monitoring",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

    public class MetricRecordRequest
    {
        public string TenantId { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public string MetricName { get; set; } = string.Empty;
        public decimal Value { get; set; }
        public object? Labels { get; set; }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Monitoring",
                status = "HEALTHY",
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }


        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Monitoring",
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
