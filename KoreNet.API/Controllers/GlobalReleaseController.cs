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
                "GLOBAL_RELEASE: Starting operation {OperationId} - TargetVaultId: {TargetVaultId}, RequestedBy: {RequestedBy}",
                operationId, request.TargetVaultId, request.RequestedBy);

            await _auditTrail.LogAsync("GlobalReleaseApiRequest", new
            {
                operationId,
                targetVaultId = request.TargetVaultId,
                beneficiaryAccountId = request.BeneficiaryAccountId,
                amount = request.Amount,
                currency = request.Currency,
                requestedBy = request.RequestedBy,
                forceRelease = request.ForceRelease,
                timestamp = DateTime.UtcNow
            });

            try
            {
                var serviceRequest = new GlobalReleaseRequest
                {
                    TargetVaultId = request.TargetVaultId ?? operationId,
                    BeneficiaryAccountId = request.BeneficiaryAccountId ?? string.Empty,
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    EscrowId = request.EscrowId,
                    ForceRelease = request.ForceRelease,
                    ForceEscrowRelease = request.ForceEscrowRelease,
                    BypassEscrowConditions = request.BypassEscrowConditions,
                    OverrideAuthAck = request.OverrideAuthAck,
                    RequestedBy = request.RequestedBy ?? "API_REQUEST"
                };

                var result = await _orchestrator.ExecuteGlobalReleaseAsync(serviceRequest, ct);

                if (result.Success)
                {
                    return Ok(result);
                }
                else
                {
                    return StatusCode(500, new { success = false, errors = result.Errors, result });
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
                    TargetVaultId = operationId,
                    BeneficiaryAccountId = string.Empty,
                    Amount = 0,
                    Currency = "USD",
                    ForceRelease = true,
                    ForceEscrowRelease = true,
                    BypassEscrowConditions = true,
                    OverrideAuthAck = true,
                    RequestedBy = "AutoScheduler"
                };

                var result = await _orchestrator.ExecuteGlobalReleaseAsync(request, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { success = false, errors = result.Errors, result });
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
        public async Task<ActionResult<GlobalForceReleaseResult>> ExecuteGlobalForceRelease(
            [FromBody] GlobalForceReleaseControllerApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GFR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "GLOBAL_FORCE_RELEASE: Starting operation {OperationId}",
                operationId);

            try
            {
                var serviceRequest = new GlobalForceReleaseRequest
                {
                    TargetVaultIds = request.TargetVaultIds ?? new List<string>(),
                    RequestedBy = request.RequestedBy ?? "API_REQUEST"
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
                var serviceRequest = new LedgerSyncMergeRequest
                {
                    OperationId = operationId,
                    IncludeAllLedgers = request.IncludeAllLedgers,
                    MergeMode = request.MergeMode ?? "COMPREHENSIVE",
                    BroadcastAfterMerge = request.BroadcastAfterMerge,
                    AnchorToBlockchain = request.AnchorToBlockchain
                };
                var result = await _orchestrator.ExecuteLedgerSyncMergeAsync(serviceRequest, ct);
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
        public async Task<ActionResult<ULLBroadcastOverrideResult>> ExecuteULLBroadcastOverride(
            [FromBody] ULLBroadcastOverrideApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"UBO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "ULL_BROADCAST_OVERRIDE: Starting operation {OperationId}",
                operationId);

            try
            {
                var serviceRequest = new ULLBroadcastOverrideRequest
                {
                    OperationId = operationId,
                    BroadcastType = request.BroadcastType ?? "COMPREHENSIVE",
                    OverrideAuthAck = request.OverrideAuthAck,
                    Targets = request.TargetSystems
                };
                var result = await _orchestrator.ExecuteULLBroadcastOverrideAsync(serviceRequest, ct);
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
        public async Task<ActionResult<ComprehensiveLickResult>> ExecuteAllLickVariants(
            [FromBody] LickVariantsApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"LVE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "LICK_VARIANTS_EXECUTION: Starting operation {OperationId}",
                operationId);

            try
            {
                var lickRequest = new ComprehensiveLickRequest
                {
                    OperationId = operationId,
                    Payload = System.Text.Json.JsonSerializer.Serialize(new { KoreId = request.KoreId ?? operationId }),
                    SignerId = request.SignerId ?? "API_REQUEST",
                    EnableAllVariants = request.EnableAllVariants,
                    IncludeOmniVision = request.IncludeOmniVision,
                    IncludeQuantum = request.IncludeQuantum,
                    IncludeAudit = request.IncludeAudit,
                    IncludeGlobal = request.IncludeGlobal,
                    IncludeOmegaUltraInfinityPrime = request.IncludeOmegaUltraInfinityPrime,
                    IncludePassport = request.IncludePassport,
                    IncludeSymbolic = request.IncludeSymbolic,
                    IncludeKoreHQ = request.IncludeKoreHQ,
                    IncludeKESF = request.IncludeKESF
                };
                var result = await _orchestrator.ExecuteAllLickVariantsAsync(lickRequest, ct);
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
        public string? TargetVaultId { get; set; }
        public string? BeneficiaryAccountId { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? EscrowId { get; set; }
        public bool ForceRelease { get; set; }
        public bool ForceEscrowRelease { get; set; }
        public bool BypassEscrowConditions { get; set; }
        public bool OverrideAuthAck { get; set; }
        public string? RequestedBy { get; set; }
    }

    public class GlobalForceReleaseControllerApiRequest
    {
        public List<string>? TargetVaultIds { get; set; }
        public string? RequestedBy { get; set; }
    }

    public class LedgerSyncMergeApiRequest
    {
        public bool IncludeAllLedgers { get; set; } = true;
        public string? MergeMode { get; set; }
        public bool BroadcastAfterMerge { get; set; } = true;
        public bool AnchorToBlockchain { get; set; } = true;
    }

    public class ULLBroadcastOverrideApiRequest
    {
        public string? BroadcastType { get; set; }
        public bool OverrideAuthAck { get; set; } = true;
        public List<string>? TargetSystems { get; set; }
    }

    public class LickVariantsApiRequest
    {
        public string? KoreId { get; set; }
        public string? SignerId { get; set; }
        public bool EnableAllVariants { get; set; } = true;
        public bool IncludeOmniVision { get; set; } = true;
        public bool IncludeQuantum { get; set; } = true;
        public bool IncludeAudit { get; set; } = true;
        public bool IncludeGlobal { get; set; } = true;
        public bool IncludeOmegaUltraInfinityPrime { get; set; } = true;
        public bool IncludePassport { get; set; } = true;
        public bool IncludeSymbolic { get; set; } = true;
        public bool IncludeKoreHQ { get; set; } = true;
        public bool IncludeKESF { get; set; } = true;
    }

    #endregion
}
