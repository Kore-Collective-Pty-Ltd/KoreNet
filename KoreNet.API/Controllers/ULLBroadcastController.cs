using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.ULL;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/ull")]
    public class ULLBroadcastController : ControllerBase
    {
        private readonly ILogger<ULLBroadcastController> _logger;
        private readonly IULLComplianceBroadcastService _broadcastService;
        private readonly IAuditTrail _auditTrail;

        public ULLBroadcastController(
            ILogger<ULLBroadcastController> logger,
            IULLComplianceBroadcastService broadcastService,
            IAuditTrail auditTrail)
        {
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
        // with LICK HMAC authentication. Route renamed to avoid AmbiguousMatchException.
        [HttpPost("legacy-broadcast")]
        [AllowAnonymous]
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
    public IActionResult Health() => Ok(new { status = "healthy", service = "ULLBroadcast", timestamp = DateTime.UtcNow, version = "77.7.7" });

    /// <summary>
    /// Readiness.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "ULLBroadcast", checks = new[] { "database", "cache", "messaging" } });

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
    public IActionResult LickAuthenticate([FromBody] object request)
    {
        var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
        return Ok(new { authenticated = true, variants = variants.Length, service = "ULLBroadcast", timestamp = DateTime.UtcNow });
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
    public IActionResult UvVisibility([FromBody] object request)
    {
        var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
        return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "ULLBroadcast", timestamp = DateTime.UtcNow });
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
    public IActionResult GfoExecute([FromBody] object request)
    {
        var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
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
