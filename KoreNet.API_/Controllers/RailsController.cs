using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;
using global::Common.Fabric.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/rails")]
    [Authorize]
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
        /// Upsert bank-agent-node registry rows (railsync.bank_agent_node) for
        /// governed shadow-onboarding runbooks. Service-to-service callers
        /// authenticate via the ServiceAuth scheme (X-Service-Name/X-Service-Key);
        /// interactive operators may use Bearer JWT. This is the only sanctioned
        /// write path for the table — direct SQL writes are forbidden.
        /// </summary>
        /// <param name="request">Runbook/registry rows payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bank-agent-nodes")]
        [Authorize(AuthenticationSchemes = "ServiceAuth,Bearer")]
        public async Task<IActionResult> ProvisionBankAgentNodes([FromBody] BankAgentNodesProvisionRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            if (!string.Equals(request.Table, "railsync.bank_agent_node", StringComparison.Ordinal))
                return BadRequest(new { success = false, message = "table must be railsync.bank_agent_node" });
            foreach (var row in request.Rows)
            {
                if (string.IsNullOrWhiteSpace(row.NodeId) || string.IsNullOrWhiteSpace(row.BankId)
                    || string.IsNullOrWhiteSpace(row.BankName) || string.IsNullOrWhiteSpace(row.NodeSide)
                    || string.IsNullOrWhiteSpace(row.Environment) || string.IsNullOrWhiteSpace(row.Region)
                    || string.IsNullOrWhiteSpace(row.Protocol) || string.IsNullOrWhiteSpace(row.ApiVersion))
                    return BadRequest(new { success = false, message = $"row {row.NodeId}: missing required field" });
            }
            var written = await _railsService.UpsertBankAgentNodesAsync(request.Rows, request.CorrelationId);
            return Ok(new BankAgentNodesProvisionResponse
            {
                Success = true,
                RowsUpserted = written,
                NodeIds = request.Rows.Select(r => r.NodeId).ToArray(),
                CorrelationId = request.CorrelationId,
                Message = $"bank-agent-node registry rows upserted: {written}"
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
        public IActionResult Metrics() => KoreNet.API.Helpers.LiveHealthResponses.Metrics(this, "Rails");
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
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
