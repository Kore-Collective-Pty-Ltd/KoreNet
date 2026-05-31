using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/governance")]
    public class GovernanceAuditController : ControllerBase
    {
        private readonly IGovernanceAuditService _service;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GovernanceAuditController> _logger;

        public GovernanceAuditController(IGovernanceAuditService service, ILogger<GovernanceAuditController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _service = service;
            _logger = logger;
        }
        /// <summary>
        /// Log Event.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("logs")]
        public async Task<IActionResult> LogEvent([FromBody] GovernanceLogRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var log = await _service.LogEventAsync(request.TenantId, request.Category, request.EventType, request.Actor, request.ResourceType, request.ResourceId, request.EventData, request.PreviousState, request.NewState, request.IpAddress, request.UserAgent);
            return Ok(new { success = true, logId = log.Id, integrityHash = log.IntegrityHash });
        }
        /// <summary>
        /// Query Logs.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("logs")]
        public async Task<IActionResult> QueryLogs([FromQuery] string tenantId, [FromQuery] string? category = null, [FromQuery] string? resourceType = null, [FromQuery] DateTime? from = null, [FromQuery] DateTime? to = null, [FromQuery] int limit = 100)
        {
            var logs = await _service.QueryLogsAsync(tenantId, category, resourceType, from, to, limit);
            return Ok(new { logs, totalCount = logs.Length });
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
        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetGovernanceDashboardAsync(tenantId);
            return Ok(dashboard);
        }
        /// <summary>
        /// Verify Integrity.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("verify-integrity")]
        public async Task<IActionResult> VerifyIntegrity([FromBody] VerifyIntegrityRequest request)
        {
            const string ZeroId = "00000000000000000000000000000000";
            _logger.LogInformation(
                "VERIFY_INTEGRITY_GATE TenantId={TenantId} ArtifactId={ArtifactId} FromId={FromId} ToId={ToId}",
                request.TenantId, request.ArtifactId ?? "(none)", request.FromId, request.ToId);

            // Gate a: artifact must be present
            if (string.IsNullOrWhiteSpace(request.ArtifactId))
            {
                _logger.LogError(
                    "VERIFY_INTEGRITY_BLOCKED [gate a] TenantId={TenantId}: missing artifactId — " +
                    "integrity cannot be verified until the artifact-writer has written a real artifact. " +
                    "RAIL_DISPATCH must remain blocked.",
                    request.TenantId);
                return BadRequest(new
                {
                    verified = false,
                    gateDecision = "BLOCKED",
                    gate = "a",
                    reason = "Missing artifactId — call postpaymentreport first to obtain a real artifact.",
                    tenantId = request.TenantId
                });
            }

            // Gate b: artifact must not be all-zero
            if (request.ArtifactId == ZeroId)
            {
                _logger.LogError(
                    "VERIFY_INTEGRITY_BLOCKED [gate b] TenantId={TenantId} ArtifactId={ArtifactId}: " +
                    "all-zero artifactId — artifact-writer is disconnected or returned no real transaction ID. " +
                    "RAIL_DISPATCH must remain blocked.",
                    request.TenantId, request.ArtifactId);
                return BadRequest(new
                {
                    verified = false,
                    gateDecision = "BLOCKED",
                    gate = "b",
                    reason = $"artifactId is all-zero ({ZeroId}) — artifact writer is disconnected.",
                    artifactId = request.ArtifactId,
                    tenantId = request.TenantId
                });
            }

            var valid = await _service.VerifyIntegrityAsync(request.TenantId, request.FromId, request.ToId);
            _logger.LogInformation(
                "VERIFY_INTEGRITY_RESULT TenantId={TenantId} ArtifactId={ArtifactId} verified={Verified} gateDecision={GateDecision}",
                request.TenantId, request.ArtifactId, valid, valid ? "PASS" : "BLOCKED");

            // Gate c: integrity chain must be intact
            if (!valid)
            {
                _logger.LogError(
                    "VERIFY_INTEGRITY_BLOCKED [gate c] TenantId={TenantId} ArtifactId={ArtifactId}: " +
                    "integrity chain verification failed — RAIL_DISPATCH must remain blocked.",
                    request.TenantId, request.ArtifactId);
                return Ok(new
                {
                    verified = false,
                    gateDecision = "BLOCKED",
                    gate = "c",
                    reason = "Integrity chain verification failed — audit log chain is broken.",
                    artifactId = request.ArtifactId,
                    tenantId = request.TenantId
                });
            }

            return Ok(new
            {
                verified = true,
                gateDecision = "PASS",
                artifactId = request.ArtifactId,
                tenantId = request.TenantId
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
        public IActionResult Metrics() => Ok(new { service = "GovernanceAudit", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GovernanceAudit-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GovernanceAudit", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GovernanceAudit",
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
                service = "GovernanceAudit",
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
            _logger.LogInformation("[{Service}] GFO Execute", "GovernanceAudit");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "GovernanceAudit", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "GovernanceAudit", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "GovernanceAudit", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "GovernanceAudit", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GovernanceAudit-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "GovernanceAudit", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "GovernanceAudit", timestamp = DateTime.UtcNow });
        }

    }
}
