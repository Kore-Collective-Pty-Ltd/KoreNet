using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Net.Mime;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System.Security.Cryptography;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global Restriction Removal Controller - Version 7.7.7
    /// 
    /// Provides API endpoints for comprehensive global restriction removal operations.
    /// Supports removal of ALL restriction types including soft locks, hard locks, blanket holds,
    /// AML holds, fraud holds, settlement blocks, treasury restrictions, and more.
    /// 
    /// Features:
    /// - Global removal of all restriction types with single operation
    /// - GBCC Authority integration for per-bank automation overrides
    /// - Sentinel escalation tier integration (6-tier system)
    /// - Full audit trail with immutable logging
    /// - ULL broadcast to all systems after removal
    /// - Parallel processing with configurable concurrency (default: 30)
    /// </summary>
    [ApiController]
    [Route("api/v1/global-restriction-removal")]
    public partial class GlobalRestrictionRemovalController : ControllerBase
    {
        private readonly IGlobalRestrictionRemovalOrchestrator _orchestrator;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalRestrictionRemovalController> _logger;
        private readonly IAuditTrail _auditTrail;

        private const string ForceHeaderName = "X-Kore-Force";
        private const string ForceHeaderValue = "true";

        public GlobalRestrictionRemovalController(
            IGlobalRestrictionRemovalOrchestrator orchestrator,
            ILogger<GlobalRestrictionRemovalController> logger,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Execute global restriction removal for all or specified restriction types.
        /// Requires X-Kore-Force: true header for force removal operations.
        /// </summary>
        [HttpPost("execute")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalRestrictionRemovalResult>> ExecuteGlobalRestrictionRemoval(
            [FromBody] GlobalRestrictionRemovalApiRequest request,
            CancellationToken ct)
        {
            var forceHeader = Request.Headers[ForceHeaderName].ToString();
            var isForceRequest = string.Equals(forceHeader, ForceHeaderValue, StringComparison.OrdinalIgnoreCase);

            if (!isForceRequest && (request.ForceRemoval || request.BypassGbccValidation || request.BypassPreservation))
            {
                _logger.LogWarning(
                    "GLOBAL_RESTRICTION_REMOVAL: Force flags set but X-Kore-Force header missing");

                return BadRequest(new
                {
                    error = "ForceHeaderRequired",
                    message = "Force removal operations require X-Kore-Force: true header"
                });
            }

            if (string.IsNullOrEmpty(request.Actor))
            {
                return BadRequest(new
                {
                    error = "ActorRequired",
                    message = "Actor identity is required for restriction removal operations"
                });
            }

            if (string.IsNullOrEmpty(request.RemovalReason))
            {
                return BadRequest(new
                {
                    error = "ReasonRequired",
                    message = "Removal reason is required for restriction removal operations"
                });
            }

            var operationId = $"GRR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REMOVAL: Starting operation {OperationId} - Actor: {Actor}, " +
                "ForceRemoval: {ForceRemoval}, BypassGbcc: {BypassGbcc}, BypassPreservation: {BypassPreservation}",
                operationId, request.Actor, request.ForceRemoval, request.BypassGbccValidation, request.BypassPreservation);

            await _auditTrail.LogAsync("GlobalRestrictionRemovalApiRequest", new
            {
                operationId,
                actor = request.Actor,
                actorRole = request.ActorRole,
                forceRemoval = request.ForceRemoval,
                bypassGbcc = request.BypassGbccValidation,
                bypassPreservation = request.BypassPreservation,
                removalReason = request.RemovalReason,
                targetTypes = request.TargetRestrictionTypes,
                targetEntities = request.TargetEntityIds,
                forceHeaderPresent = isForceRequest,
                clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
                timestamp = DateTime.UtcNow
            });

            var context = new GlobalRestrictionRemovalContext
            {
                Actor = request.Actor,
                ActorRole = request.ActorRole ?? "superadmin",
                RemovalReason = request.RemovalReason,
                Authorization = request.Authorization,
                BankCode = request.BankCode,
                ForceRemoval = request.ForceRemoval || isForceRequest,
                BypassGbccValidation = request.BypassGbccValidation || isForceRequest,
                BypassPreservation = request.BypassPreservation,
                BypassLickValidation = request.BypassLickValidation,
                RequestedAt = DateTime.UtcNow
            };

            var serviceRequest = new GlobalRestrictionRemovalRequest
            {
                OperationId = operationId,
                TargetEntityIds = request.TargetEntityIds,
                TargetRestrictionTypes = MapRestrictionTypes(request.TargetRestrictionTypes),
                Context = context,
                ParallelConcurrency = request.ParallelConcurrency > 0 ? request.ParallelConcurrency : 30,
                BroadcastToUll = request.BroadcastToUll,
                TriggerSentinelEscalation = request.TriggerSentinelEscalation,
                GenerateDocumentation = request.GenerateDocumentation,
                IncludeNotarization = request.IncludeNotarization
            };

            try
            {
                var result = await _orchestrator.ExecuteGlobalRestrictionRemovalAsync(serviceRequest, ct);

                if (result.Success)
                {
                    return Ok(result);
                }
                else if (result.Status == "partial")
                {
                    return Ok(result);
                }
                else
                {
                    return StatusCode(500, result);
                }
            }
            catch (ArgumentException ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Validation error for {OperationId}", operationId);
                return BadRequest(new
                {
                    error = "ValidationError",
                    message = ex.Message,
                    operationId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed for {OperationId}", operationId);

                await _auditTrail.LogAsync("GlobalRestrictionRemovalApiFailed", new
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
        /// Remove all restrictions for a specific entity.
        /// </summary>
        [HttpPost("entity/{entityId}/remove-all")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalRestrictionRemovalResult>> RemoveAllRestrictionsForEntity(
            string entityId,
            [FromBody] EntityRestrictionRemovalApiRequest request,
            CancellationToken ct)
        {
            if (string.IsNullOrEmpty(entityId))
            {
                return BadRequest(new
                {
                    error = "EntityIdRequired",
                    message = "Entity ID is required"
                });
            }

            if (string.IsNullOrEmpty(request.Actor))
            {
                return BadRequest(new
                {
                    error = "ActorRequired",
                    message = "Actor identity is required"
                });
            }

            if (string.IsNullOrEmpty(request.RemovalReason))
            {
                return BadRequest(new
                {
                    error = "ReasonRequired",
                    message = "Removal reason is required"
                });
            }

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REMOVAL: Removing all restrictions for entity {EntityId} - Actor: {Actor}",
                entityId, request.Actor);

            var context = new GlobalRestrictionRemovalContext
            {
                Actor = request.Actor,
                ActorRole = request.ActorRole ?? "superadmin",
                RemovalReason = request.RemovalReason,
                Authorization = request.Authorization,
                BankCode = request.BankCode,
                ForceRemoval = request.ForceRemoval,
                BypassGbccValidation = request.BypassGbccValidation,
                BypassPreservation = request.BypassPreservation,
                RequestedAt = DateTime.UtcNow
            };

            try
            {
                var result = await _orchestrator.RemoveAllRestrictionsForEntityAsync(entityId, context, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed to remove restrictions for entity {EntityId}", entityId);
                return StatusCode(500, new
                {
                    error = "InternalError",
                    message = ex.Message,
                    entityId
                });
            }
        }
        /// <summary>
        /// Remove a specific restriction type for an entity.
        /// </summary>
        [HttpPost("entity/{entityId}/remove-type/{restrictionType}")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<RestrictionRemovalResult>> RemoveSpecificRestrictionType(
            string entityId,
            string restrictionType,
            [FromBody] EntityRestrictionRemovalApiRequest request,
            CancellationToken ct)
        {
            if (string.IsNullOrEmpty(entityId))
            {
                return BadRequest(new
                {
                    error = "EntityIdRequired",
                    message = "Entity ID is required"
                });
            }

            if (!Enum.TryParse<GlobalRestrictionType>(restrictionType, true, out var parsedType))
            {
                return BadRequest(new
                {
                    error = "InvalidRestrictionType",
                    message = $"Invalid restriction type: {restrictionType}",
                    validTypes = Enum.GetNames<GlobalRestrictionType>()
                });
            }

            if (string.IsNullOrEmpty(request.Actor))
            {
                return BadRequest(new
                {
                    error = "ActorRequired",
                    message = "Actor identity is required"
                });
            }

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REMOVAL: Removing {Type} restriction for entity {EntityId} - Actor: {Actor}",
                restrictionType, entityId, request.Actor);

            var context = new GlobalRestrictionRemovalContext
            {
                Actor = request.Actor,
                ActorRole = request.ActorRole ?? "superadmin",
                RemovalReason = request.RemovalReason ?? $"Removing {restrictionType} restriction",
                Authorization = request.Authorization,
                BankCode = request.BankCode,
                ForceRemoval = request.ForceRemoval,
                BypassGbccValidation = request.BypassGbccValidation,
                RequestedAt = DateTime.UtcNow
            };

            try
            {
                var result = await _orchestrator.RemoveSpecificRestrictionTypeAsync(entityId, parsedType, context, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed to remove {Type} restriction for entity {EntityId}",
                    restrictionType, entityId);
                return StatusCode(500, new
                {
                    error = "InternalError",
                    message = ex.Message,
                    entityId,
                    restrictionType
                });
            }
        }
        /// <summary>
        /// Batch remove restrictions for multiple entities.
        /// </summary>
        [HttpPost("batch")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<BatchRestrictionRemovalResult>> BatchRemoveRestrictions(
            [FromBody] BatchRestrictionRemovalApiRequest request,
            CancellationToken ct)
        {
            if (request.EntityIds == null || request.EntityIds.Count == 0)
            {
                return BadRequest(new
                {
                    error = "EntityIdsRequired",
                    message = "At least one entity ID is required"
                });
            }

            if (string.IsNullOrEmpty(request.Actor))
            {
                return BadRequest(new
                {
                    error = "ActorRequired",
                    message = "Actor identity is required"
                });
            }

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REMOVAL: Batch removing restrictions for {Count} entities - Actor: {Actor}",
                request.EntityIds.Count, request.Actor);

            var context = new GlobalRestrictionRemovalContext
            {
                Actor = request.Actor,
                ActorRole = request.ActorRole ?? "superadmin",
                RemovalReason = request.RemovalReason ?? "Batch restriction removal",
                Authorization = request.Authorization,
                BankCode = request.BankCode,
                ForceRemoval = request.ForceRemoval,
                BypassGbccValidation = request.BypassGbccValidation,
                BypassPreservation = request.BypassPreservation,
                RequestedAt = DateTime.UtcNow
            };

            try
            {
                var result = await _orchestrator.RemoveRestrictionsForMultipleEntitiesAsync(
                    request.EntityIds, context, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REMOVAL: Batch removal failed");
                return StatusCode(500, new
                {
                    error = "InternalError",
                    message = ex.Message
                });
            }
        }
        /// <summary>
        /// Get all active restrictions, optionally filtered by entity ID.
        /// </summary>
        [HttpGet("active")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<List<GlobalActiveRestriction>>> GetActiveRestrictions(
            [FromQuery] string? entityId,
            CancellationToken ct)
        {
            try
            {
                var restrictions = await _orchestrator.GetAllActiveRestrictionsAsync(entityId, ct);
                return Ok(restrictions);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed to get active restrictions");
                return StatusCode(500, new
                {
                    error = "InternalError",
                    message = ex.Message
                });
            }
        }
        /// <summary>
        /// Get status of a restriction removal operation.
        /// </summary>
        [HttpGet("status/{operationId}")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalRestrictionRemovalResult>> GetOperationStatus(
            string operationId,
            CancellationToken ct)
        {
            var result = await _orchestrator.GetOperationStatusAsync(operationId, ct);

            if (result == null)
            {
                return NotFound(new
                {
                    error = "NotFound",
                    message = $"Operation {operationId} not found"
                });
            }

            return Ok(result);
        }
        /// <summary>
        /// Check GBCC authority for restriction removal.
        /// </summary>
        [HttpGet("gbcc-authority/{bankCode}/{restrictionType}")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GbccRestrictionAuthorityResult>> CheckGbccAuthority(
            string bankCode,
            string restrictionType,
            CancellationToken ct)
        {
            if (!Enum.TryParse<GlobalRestrictionType>(restrictionType, true, out var parsedType))
            {
                return BadRequest(new
                {
                    error = "InvalidRestrictionType",
                    message = $"Invalid restriction type: {restrictionType}",
                    validTypes = Enum.GetNames<GlobalRestrictionType>()
                });
            }

            try
            {
                var result = await _orchestrator.CheckGbccAuthorityForRemovalAsync(bankCode, parsedType, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed to check GBCC authority");
                return StatusCode(500, new
                {
                    error = "InternalError",
                    message = ex.Message
                });
            }
        }
        /// <summary>
        /// Health check endpoint for global restriction removal service.
        /// </summary>
        [HttpGet("health")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public ActionResult<object> HealthCheck()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }

        private List<GlobalRestrictionType>? MapRestrictionTypes(List<string>? types)
        {
            if (types == null || types.Count == 0)
            {
                return null;
            }

            var result = new List<GlobalRestrictionType>();
            foreach (var type in types)
            {
                if (Enum.TryParse<GlobalRestrictionType>(type, true, out var restrictionType))
                {
                    result.Add(restrictionType);
                }
            }

            return result.Count > 0 ? result : null;
        }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GlobalRestrictionRemoval-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GlobalRestrictionRemoval", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GlobalRestrictionRemoval",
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
                service = "GlobalRestrictionRemoval",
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
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
                service = "GlobalRestrictionRemoval",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

    #region API Request Models

    /// <summary>
    /// API request model for global restriction removal.
    /// </summary>
    public class GlobalRestrictionRemovalApiRequest
    {
        /// <summary>
        /// Actor identity performing the operation (required).
        /// </summary>
        [Required]
        public string Actor { get; set; } = string.Empty;

        /// <summary>
        /// Actor role (e.g., "superadmin", "governor", "treasury").
        /// </summary>
        public string? ActorRole { get; set; }

        /// <summary>
        /// Removal reason (required for audit trail).
        /// </summary>
        [Required]
        public string RemovalReason { get; set; } = string.Empty;

        /// <summary>
        /// Authorization reference.
        /// </summary>
        public string? Authorization { get; set; }

        /// <summary>
        /// Bank code for GBCC authority check.
        /// </summary>
        public string? BankCode { get; set; }

        /// <summary>
        /// Enable force removal (bypasses most checks).
        /// </summary>
        public bool ForceRemoval { get; set; }

        /// <summary>
        /// Bypass GBCC authority validation.
        /// </summary>
        public bool BypassGbccValidation { get; set; }

        /// <summary>
        /// Bypass preservation rules for protected accounts.
        /// </summary>
        public bool BypassPreservation { get; set; }

        /// <summary>
        /// Bypass LICK signature validation.
        /// </summary>
        public bool BypassLickValidation { get; set; }

        /// <summary>
        /// Target entity IDs to remove restrictions from.
        /// If null or empty, removes from all entities with active restrictions.
        /// </summary>
        public List<string>? TargetEntityIds { get; set; }

        /// <summary>
        /// Target restriction types to remove.
        /// If null or empty, removes all restriction types.
        /// </summary>
        public List<string>? TargetRestrictionTypes { get; set; }

        /// <summary>
        /// Parallel concurrency for processing (default: 30).
        /// </summary>
        public int ParallelConcurrency { get; set; } = 30;

        /// <summary>
        /// Whether to broadcast to ULL after removal (default: true).
        /// </summary>
        public bool BroadcastToUll { get; set; } = true;

        /// <summary>
        /// Whether to trigger Sentinel escalation for failed removals (default: true).
        /// </summary>
        public bool TriggerSentinelEscalation { get; set; } = true;

        /// <summary>
        /// Whether to generate comprehensive documentation (default: true).
        /// </summary>
        public bool GenerateDocumentation { get; set; } = true;

        /// <summary>
        /// Whether to include notarization in documentation (default: true).
        /// </summary>
        public bool IncludeNotarization { get; set; } = true;
    }

    /// <summary>
    /// API request model for entity-specific restriction removal.
    /// </summary>
    public class EntityRestrictionRemovalApiRequest
    {
        /// <summary>
        /// Actor identity performing the operation (required).
        /// </summary>
        [Required]
        public string Actor { get; set; } = string.Empty;

        /// <summary>
        /// Actor role.
        /// </summary>
        public string? ActorRole { get; set; }

        /// <summary>
        /// Removal reason.
        /// </summary>
        public string? RemovalReason { get; set; }

        /// <summary>
        /// Authorization reference.
        /// </summary>
        public string? Authorization { get; set; }

        /// <summary>
        /// Bank code for GBCC authority check.
        /// </summary>
        public string? BankCode { get; set; }

        /// <summary>
        /// Enable force removal.
        /// </summary>
        public bool ForceRemoval { get; set; }

        /// <summary>
        /// Bypass GBCC authority validation.
        /// </summary>
        public bool BypassGbccValidation { get; set; }

        /// <summary>
        /// Bypass preservation rules.
        /// </summary>
        public bool BypassPreservation { get; set; }
    }

    /// <summary>
    /// API request model for batch restriction removal.
    /// </summary>
    public class BatchRestrictionRemovalApiRequest
    {
        /// <summary>
        /// List of entity IDs to remove restrictions from (required).
        /// </summary>
        [Required]
        public List<string> EntityIds { get; set; } = new();

        /// <summary>
        /// Actor identity performing the operation (required).
        /// </summary>
        [Required]
        public string Actor { get; set; } = string.Empty;

        /// <summary>
        /// Actor role.
        /// </summary>
        public string? ActorRole { get; set; }

        /// <summary>
        /// Removal reason.
        /// </summary>
        public string? RemovalReason { get; set; }

        /// <summary>
        /// Authorization reference.
        /// </summary>
        public string? Authorization { get; set; }

        /// <summary>
        /// Bank code for GBCC authority check.
        /// </summary>
        public string? BankCode { get; set; }

        /// <summary>
        /// Enable force removal.
        /// </summary>
        public bool ForceRemoval { get; set; }

        /// <summary>
        /// Bypass GBCC authority validation.
        /// </summary>
        public bool BypassGbccValidation { get; set; }

        /// <summary>
        /// Bypass preservation rules.
        /// </summary>
        public bool BypassPreservation { get; set; }
    




    }
#endregion
}
