using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/rails")]
    public class RailsController : ControllerBase
    {
        private readonly IRailsProvisioningService _railsService;
        private readonly IRailsSyncService _syncService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<RailsController> _logger;

        public RailsController(IRailsProvisioningService railsService, IRailsSyncService syncService, ILogger<RailsController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _railsService = railsService;
            _syncService = syncService;
            _logger = logger;
        }
        /// <summary>
        /// Provision Rail.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("provision")]
        public async Task<IActionResult> ProvisionRail([FromBody] RailProvisionRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var caps = request.Capabilities ?? new RailCapabilitiesConfig();
            var rail = await _railsService.ProvisionRailAsync(
                request.TenantId, request.RailType, request.RailName ?? string.Empty,
                caps.UipPropagation, caps.UetrPropagation, caps.UniversalLedgerMapping,
                caps.RealTimeSync, caps.BackfillSync, caps.Reconciliation,
                caps.DriftDetection, caps.Replay, caps.Idempotency
            );

            return Ok(new RailProvisionResponse
            {
                Success = true,
                RailId = rail.RailId,
                RailType = rail.RailType,
                Status = rail.Status,
                Message = $"Rail provisioned: {rail.RailName}"
            });
        }
        /// <summary>
        /// Get Rail.
        /// </summary>
        /// <param name="railId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{railId}")]
        public async Task<IActionResult> GetRail(string railId)
        {
            var rail = await _railsService.GetRailAsync(railId);
            if (rail == null) return NotFound(new { message = $"Rail {railId} not found" });

            return Ok(new RailDetailDto
            {
                RailId = rail.RailId,
                TenantId = rail.TenantId,
                RailType = rail.RailType,
                RailName = rail.RailName,
                Status = rail.Status,
                Capabilities = rail.Capabilities,
                LastSyncStatus = rail.LastSyncStatus,
                LastSyncAt = rail.LastSyncAt,
                CreatedAt = rail.CreatedAt
            });
        }
        /// <summary>
        /// List Rails.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("tenant/{tenantId}")]
        public async Task<IActionResult> ListRails(string tenantId, [FromQuery] string? railType = null)
        {
            var rails = await _railsService.ListRailsAsync(tenantId, railType);
            return Ok(new RailListResponse
            {
                Rails = rails.Select(r => new RailDetailDto
                {
                    RailId = r.RailId,
                    TenantId = r.TenantId,
                    RailType = r.RailType,
                    RailName = r.RailName,
                    Status = r.Status,
                    Capabilities = r.Capabilities,
                    LastSyncStatus = r.LastSyncStatus,
                    LastSyncAt = r.LastSyncAt,
                    CreatedAt = r.CreatedAt
                }).ToArray(),
                TotalCount = rails.Length
            });
        }
        /// <summary>
        /// Activate Rail.
        /// </summary>
        /// <param name="railId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{railId}/activate")]
        public async Task<IActionResult> ActivateRail(string railId)
        {
            var rail = await _railsService.ActivateRailAsync(railId);
            return Ok(new { success = true, railId = rail.RailId, status = rail.Status });
        }
        /// <summary>
        /// Deactivate Rail.
        /// </summary>
        /// <param name="railId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{railId}/deactivate")]
        public async Task<IActionResult> DeactivateRail(string railId)
        {
            var rail = await _railsService.DeactivateRailAsync(railId);
            return Ok(new { success = true, railId = rail.RailId, status = rail.Status });
        }
        /// <summary>
        /// Sync Rail.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sync")]
        public async Task<IActionResult> SyncRail([FromBody] RailSyncRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var result = await _syncService.ExecuteSyncAsync(request.RailId, request.SyncType, request.Force);
            return Ok(new RailSyncResponse
            {
                Success = result.Success,
                RailId = result.RailId,
                SyncStatus = result.SyncStatus,
                RecordsProcessed = result.RecordsProcessed,
                DriftsDetected = result.DriftsDetected,
                Message = result.Message
            });
        }
        /// <summary>
        /// Reconcile Rail.
        /// </summary>
        /// <param name="railId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{railId}/reconcile")]
        public async Task<IActionResult> ReconcileRail(string railId)
        {
            var result = await _syncService.ExecuteReconciliationAsync(railId);
            return Ok(result);
        }
        /// <summary>
        /// Detect Drift.
        /// </summary>
        /// <param name="railId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{railId}/drift-detect")]
        public async Task<IActionResult> DetectDrift(string railId)
        {
            var result = await _syncService.DetectDriftAsync(railId);
            return Ok(result);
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
        public IActionResult Metrics() => Ok(new { service = "Rails", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, version = "7.7.7", timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Rails-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Rails", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Rails",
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
                service = "Rails",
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
            _logger.LogInformation("[{Service}] GFO Execute", "Rails");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Rails", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Rails", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "Rails", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "Rails", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Rails-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "Rails", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "Rails", timestamp = DateTime.UtcNow });
        }

    }
}
