using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Net.Mime;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global Release Controller - Version 7.7.7
    /// 
    /// Provides API endpoints for comprehensive global release operations including:
    /// - Global force release with ledger sync merge
    /// - ULL broadcast override
    /// - Auth/Ack override operations
    /// - Force release to beneficiary ledger
    /// - All 21 LICK variants execution
    /// </summary>
    [ApiController]
    [Route("api/global-release")]
    public class GlobalReleaseController : ControllerBase
    {
        private readonly IGlobalReleaseOrchestrator _orchestrator;
        private readonly ILogger<GlobalReleaseController> _logger;
        private readonly IAuditTrail _auditTrail;

        public GlobalReleaseController(
            IGlobalReleaseOrchestrator orchestrator,
            ILogger<GlobalReleaseController> logger,
            IAuditTrail auditTrail)
        {
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }

        /// <summary>
        /// Execute global release operation with all LICK variants.
        /// </summary>
        [HttpPost("execute")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalReleaseResult>> ExecuteGlobalRelease(
            [FromBody] GlobalReleaseApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GRL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "GLOBAL_RELEASE: Starting operation {OperationId} - KoreId: {KoreId}, RequestedBy: {RequestedBy}",
                operationId, request.KoreId, request.RequestedBy);

            await _auditTrail.LogAsync("GlobalReleaseApiRequest", new
            {
                operationId,
                koreId = request.KoreId,
                uetr = request.Uetr,
                requestedBy = request.RequestedBy,
                forceRelease = request.ForceRelease,
                executeGfoProtocol = request.ExecuteGfoProtocol,
                timestamp = DateTime.UtcNow
            });

            try
            {
                var serviceRequest = new GlobalReleaseRequest
                {
                    OperationId = operationId,
                    KoreId = request.KoreId ?? operationId,
                    Uetr = request.Uetr ?? Guid.NewGuid().ToString().ToUpper(),
                    RequestedBy = request.RequestedBy ?? "API_REQUEST",
                    ForceRelease = request.ForceRelease,
                    ExecuteGfoProtocol = request.ExecuteGfoProtocol,
                    SyncAllLedgers = request.SyncAllLedgers,
                    BroadcastToUll = request.BroadcastToUll,
                    LickVariants = request.LickVariants
                };

                var result = await _orchestrator.ExecuteGlobalReleaseAsync(serviceRequest, ct);

                if (result.Success)
                {
                    return Ok(result);
                }
                else
                {
                    return StatusCode(500, result);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RELEASE: Failed for {OperationId}", operationId);

                await _auditTrail.LogAsync("GlobalReleaseApiFailed", new
                {
                    operationId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new
                {
                    error = "InternalError",
                    message = ex.Message,
                    operationId
                });
            }
        }

        /// <summary>
        /// Execute global release with auto-configuration (AllowAnonymous for scheduled jobs).
        /// </summary>
        [HttpPost("execute-auto")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(GlobalReleaseResult), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteGlobalReleaseAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global release");

                var operationId = $"GRL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

                var request = new GlobalReleaseRequest
                {
                    OperationId = operationId,
                    KoreId = operationId,
                    Uetr = Guid.NewGuid().ToString().ToUpper(),
                    RequestedBy = "AutoScheduler",
                    ForceRelease = true,
                    ExecuteGfoProtocol = true,
                    SyncAllLedgers = true,
                    BroadcastToUll = true
                };

                var result = await _orchestrator.ExecuteGlobalReleaseAsync(request, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global release");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// Execute global force release operation.
        /// </summary>
        [HttpPost("force-release")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalReleaseResult>> ExecuteGlobalForceRelease(
            [FromBody] GlobalReleaseApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GFR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "GLOBAL_FORCE_RELEASE: Starting operation {OperationId}",
                operationId);

            try
            {
                var serviceRequest = new GlobalReleaseRequest
                {
                    OperationId = operationId,
                    KoreId = request.KoreId ?? operationId,
                    Uetr = request.Uetr ?? Guid.NewGuid().ToString().ToUpper(),
                    RequestedBy = request.RequestedBy ?? "API_REQUEST",
                    ForceRelease = true,
                    ExecuteGfoProtocol = true,
                    SyncAllLedgers = true,
                    BroadcastToUll = true
                };

                var result = await _orchestrator.ExecuteGlobalForceReleaseAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_FORCE_RELEASE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        /// <summary>
        /// Execute ledger sync merge operation.
        /// </summary>
        [HttpPost("ledger-sync-merge")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<LedgerSyncMergeResult>> ExecuteLedgerSyncMerge(
            [FromBody] LedgerSyncMergeApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"LSM-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "LEDGER_SYNC_MERGE: Starting operation {OperationId}",
                operationId);

            try
            {
                var result = await _orchestrator.ExecuteLedgerSyncMergeAsync(
                    request.KoreId ?? operationId,
                    request.TargetLedgers,
                    ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER_SYNC_MERGE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        /// <summary>
        /// Execute ULL broadcast override operation.
        /// </summary>
        [HttpPost("ull-broadcast-override")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<ULLBroadcastResult>> ExecuteULLBroadcastOverride(
            [FromBody] ULLBroadcastOverrideApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"UBO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "ULL_BROADCAST_OVERRIDE: Starting operation {OperationId}",
                operationId);

            try
            {
                var result = await _orchestrator.ExecuteULLBroadcastOverrideAsync(
                    request.KoreId ?? operationId,
                    request.TargetSystems,
                    ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ULL_BROADCAST_OVERRIDE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        /// <summary>
        /// Execute all LICK variants for a transaction.
        /// </summary>
        [HttpPost("execute-all-lick-variants")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<LickVariantsExecutionResult>> ExecuteAllLickVariants(
            [FromBody] LickVariantsApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"LVE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "LICK_VARIANTS_EXECUTION: Starting operation {OperationId}",
                operationId);

            try
            {
                var result = await _orchestrator.ExecuteAllLickVariantsAsync(
                    request.KoreId ?? operationId,
                    request.LickVariants,
                    ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK_VARIANTS_EXECUTION: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        /// <summary>
        /// Health check endpoint for global release service.
        /// </summary>
        [HttpGet("health")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public ActionResult<object> HealthCheck()
        {
            return Ok(new
            {
                service = "GlobalReleaseOrchestrator",
                version = "7.7.7",
                status = "healthy",
                timestamp = DateTime.UtcNow,
                capabilities = new[]
                {
                    "global_release",
                    "global_force_release",
                    "ledger_sync_merge",
                    "ull_broadcast_override",
                    "auth_ack_override",
                    "force_release_to_beneficiary",
                    "all_lick_variants_execution",
                    "gfo_protocol_16_operations"
                },
                lickVariants = new[]
                {
                    "LICK_STANDARD", "LICK_ENHANCED", "LICK_SOVEREIGN", "LICK_CELESTIAL",
                    "LICK_QUANTUM", "LICK_OMEGA", "LICK_ULTRA", "LICK_INFINITY",
                    "LICK_PRIME", "LICK_GENESIS", "LICK_TRANSCENDENTAL", "LICK_PASSPORT",
                    "LICK_SYMBOLIC", "LICK_WORLD_EXPERT", "LICK_MILITARY",
                    "LICK_OMEGA_CELESTIAL", "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
                    "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM", "LICK_OMEGA_ULTRA_PRIME_INFINITY",
                    "LICK_PRIMEVAL_GRANDMASTER", "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
                }
            });
        }
    }

    #region API Request Models

    public class GlobalReleaseApiRequest
    {
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? RequestedBy { get; set; }
        public bool ForceRelease { get; set; }
        public bool ExecuteGfoProtocol { get; set; } = true;
        public bool SyncAllLedgers { get; set; } = true;
        public bool BroadcastToUll { get; set; } = true;
        public List<string>? LickVariants { get; set; }
    }

    public class LedgerSyncMergeApiRequest
    {
        public string? KoreId { get; set; }
        public List<string>? TargetLedgers { get; set; }
    }

    public class ULLBroadcastOverrideApiRequest
    {
        public string? KoreId { get; set; }
        public List<string>? TargetSystems { get; set; }
    }

    public class LickVariantsApiRequest
    {
        public string? KoreId { get; set; }
        public List<string>? LickVariants { get; set; }
    }

    #endregion
}
