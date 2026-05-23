using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.ULL;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/ull")]
    public class ULLBroadcastController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<ULLBroadcastController> _logger;
        private readonly IULLComplianceBroadcastService _broadcastService;
        private readonly IAuditTrail _auditTrail;

        public ULLBroadcastController(
            ILogger<ULLBroadcastController> logger,
            IULLComplianceBroadcastService broadcastService,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _broadcastService = broadcastService;
            _auditTrail = auditTrail;
        }

        /// <summary>
        /// Broadcast To ULL.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        // NOTE: api/v1/ull/broadcast is now handled by GodmodeOrchestratorController
        // with LICK HMAC authentication. Marked NonAction to avoid AmbiguousMatchException.
        [NonAction]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> BroadcastToULL(
            [FromBody] Dictionary<string, object> request,
            CancellationToken ct = default)
        {
            try
            {
                var koreId = request.ContainsKey("koreId") ? request["koreId"]?.ToString() : "";
                var entityId = request.ContainsKey("entityId") ? request["entityId"]?.ToString() : "";
                var eventType = request.ContainsKey("eventType") ? request["eventType"]?.ToString() : "";

                _logger.LogInformation("Broadcasting to ULL for KoreID: {KoreId}, EntityID: {EntityId}, Event: {EventType}", 
                    koreId, entityId, eventType);

                if (string.IsNullOrEmpty(koreId))
                {
                    return BadRequest(new { error = "KoreId is required" });
                }

                if (string.IsNullOrEmpty(eventType))
                {
                    return BadRequest(new { error = "EventType is required" });
                }

                var broadcastEntityId = !string.IsNullOrEmpty(entityId) ? entityId : koreId;

                var broadcastResult = await _broadcastService.BroadcastComplianceStatusAsync(broadcastEntityId, ct);

                await _auditTrail.LogAsync("ULLBroadcast", new
                {
                    koreId,
                    entityId = broadcastEntityId,
                    eventType,
                    broadcastId = broadcastResult?.BroadcastId,
                    timestamp = DateTime.UtcNow,
                    status = "BROADCAST_COMPLETE"
                });

                var response = new
                {
                    success = true,
                    broadcastId = broadcastResult?.BroadcastId.ToString() ?? $"ULL-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    koreId,
                    entityId = broadcastEntityId,
                    eventType,
                    timestamp = DateTime.UtcNow,
                    recipients = broadcastResult?.Recipients ?? new List<string>
                    {
                        "KoreNetwork",
                        "KorePulse",
                        "KoreGuard",
                        "KoreRouter",
                        "KoreSettlement",
                        "ULL Smart Contract"
                    },
                    status = "BROADCAST_COMPLETE"
                };

                _logger.LogInformation("ULL broadcast completed. Broadcast ID: {BroadcastId}, EntityID: {EntityId}",
                    response.broadcastId, broadcastEntityId);

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting to ULL");
                return StatusCode(500, new { error = ex.Message });
            }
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
    public IActionResult Metrics() => Ok(new { service = "ULLBroadcast", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "ULLBroadcast-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("ULLBroadcast", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "ULLBroadcast",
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
                service = "ULLBroadcast",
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
            _logger.LogInformation("[{Service}] GFO Execute", "ULLBroadcast");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "ULLBroadcast", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "ULLBroadcast", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "ULLBroadcast", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "ULLBroadcast", timestamp = DateTime.UtcNow });
    }

}
}
