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
    /// Global Restriction Revocation Controller - Version 7.7.7
    /// 
    /// Provides API endpoints for permanent, authoritative revocation of restrictions:
    /// - Permanent revocation (vs temporary removal)
    /// - Blockchain anchoring for immutability
    /// - 50 parallel concurrency
    /// - 21 LICK variants
    /// - Four-signatory notarization
    /// - Master Prompt REV 7.7.7 authority enforcement
    /// </summary>
    [ApiController]
    [Route("api/v1/global-restriction-revocation")]
    public class GlobalRestrictionRevocationController : ControllerBase
    {
        private readonly IGlobalRestrictionRevocationOrchestrator _orchestrator;
        private readonly ILogger<GlobalRestrictionRevocationController> _logger;
        private readonly IAuditTrail _auditTrail;

        private const string ForceHeaderName = "X-Kore-Force";
        private const string ForceHeaderValue = "true";

        public GlobalRestrictionRevocationController(
            IGlobalRestrictionRevocationOrchestrator orchestrator,
            ILogger<GlobalRestrictionRevocationController> logger,
            IAuditTrail auditTrail)
        {
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }

        /// <summary>
        /// Execute global restriction revocation with blockchain anchoring.
        /// </summary>
        [HttpPost("execute")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalRestrictionRevocationResult>> ExecuteGlobalRevocation(
            [FromBody] GlobalRestrictionRevocationApiRequest request,
            CancellationToken ct)
        {
            var forceHeader = Request.Headers[ForceHeaderName].ToString();
            var isForceRequest = string.Equals(forceHeader, ForceHeaderValue, StringComparison.OrdinalIgnoreCase);

            if (string.IsNullOrEmpty(request.Actor))
            {
                return BadRequest(new
                {
                    error = "ActorRequired",
                    message = "Actor identity is required for revocation operations"
                });
            }

            if (string.IsNullOrEmpty(request.RevocationReason))
            {
                return BadRequest(new
                {
                    error = "ReasonRequired",
                    message = "Revocation reason is required for audit trail"
                });
            }

            var operationId = $"GRV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REVOCATION: Starting operation {OperationId} - Actor: {Actor}, " +
                "ForceRevocation: {ForceRevocation}, IncludeBlockchainAnchoring: {IncludeBlockchainAnchoring}",
                operationId, request.Actor, request.ForceRevocation, request.IncludeBlockchainAnchoring);

            await _auditTrail.LogAsync("GlobalRestrictionRevocationApiRequest", new
            {
                operationId,
                actor = request.Actor,
                actorRole = request.ActorRole,
                forceRevocation = request.ForceRevocation,
                bypassGbcc = request.BypassGbccValidation,
                includeBlockchainAnchoring = request.IncludeBlockchainAnchoring,
                revocationReason = request.RevocationReason,
                fourSignatories = request.FourSignatories,
                forceHeaderPresent = isForceRequest,
                clientIp = HttpContext.Connection.RemoteIpAddress?.ToString(),
                timestamp = DateTime.UtcNow
            });

            var context = new GlobalRestrictionRevocationContext
            {
                Actor = request.Actor,
                ActorRole = request.ActorRole ?? "superadmin",
                RevocationReason = request.RevocationReason,
                Authorization = request.Authorization ?? "MASTER_PROMPT_REV_7.7.7",
                BankCode = request.BankCode,
                ForceRevocation = request.ForceRevocation || isForceRequest,
                BypassGbccValidation = request.BypassGbccValidation || isForceRequest,
                RequestedAt = DateTime.UtcNow
            };

            var serviceRequest = new GlobalRestrictionRevocationRequest
            {
                OperationId = operationId,
                TargetEntityIds = request.TargetEntityIds,
                TargetRestrictionTypes = request.TargetRestrictionTypes,
                Context = context,
                ParallelConcurrency = request.ParallelConcurrency > 0 ? request.ParallelConcurrency : 50,
                IncludeBlockchainAnchoring = request.IncludeBlockchainAnchoring,
                GenerateDocumentation = request.GenerateDocumentation,
                IncludeNotarization = request.IncludeNotarization,
                FourSignatories = request.FourSignatories ?? new List<string>
                {
                    "Bryan Wayne Maiden",
                    "Governor",
                    "Kore Society",
                    "General Benjii"
                }
            };

            try
            {
                var result = await _orchestrator.ExecuteGlobalRevocationAsync(serviceRequest, ct);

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
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REVOCATION: Failed for {OperationId}", operationId);

                await _auditTrail.LogAsync("GlobalRestrictionRevocationApiFailed", new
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
        /// Execute global revocation with auto-configuration (AllowAnonymous for scheduled jobs).
        /// </summary>
        [HttpPost("execute-auto")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(GlobalRestrictionRevocationResult), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteGlobalRevocationAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global restriction revocation");

                var operationId = $"GRV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

                var context = new GlobalRestrictionRevocationContext
                {
                    Actor = "AutoScheduler",
                    ActorRole = "system",
                    RevocationReason = "Scheduled global restriction revocation",
                    Authorization = "MASTER_PROMPT_REV_7.7.7",
                    ForceRevocation = true,
                    BypassGbccValidation = true,
                    RequestedAt = DateTime.UtcNow
                };

                var request = new GlobalRestrictionRevocationRequest
                {
                    OperationId = operationId,
                    Context = context,
                    ParallelConcurrency = 50,
                    IncludeBlockchainAnchoring = true,
                    GenerateDocumentation = true,
                    IncludeNotarization = true,
                    FourSignatories = new List<string>
                    {
                        "Bryan Wayne Maiden",
                        "Governor",
                        "Kore Society",
                        "General Benjii"
                    }
                };

                var result = await _orchestrator.ExecuteGlobalRevocationAsync(request, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global restriction revocation");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// Execute blanket revocation for all restrictions of a specific type.
        /// </summary>
        [HttpPost("blanket-revocation/{restrictionType}")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalRestrictionRevocationResult>> ExecuteBlanketRevocation(
            string restrictionType,
            [FromBody] BlanketRevocationApiRequest request,
            CancellationToken ct)
        {
            if (string.IsNullOrEmpty(request.Actor))
            {
                return BadRequest(new
                {
                    error = "ActorRequired",
                    message = "Actor identity is required"
                });
            }

            var operationId = $"GBR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "GLOBAL_BLANKET_REVOCATION: Starting operation {OperationId} for type {Type}",
                operationId, restrictionType);

            var context = new GlobalRestrictionRevocationContext
            {
                Actor = request.Actor,
                ActorRole = request.ActorRole ?? "superadmin",
                RevocationReason = request.RevocationReason ?? $"Blanket revocation of {restrictionType}",
                Authorization = request.Authorization ?? "MASTER_PROMPT_REV_7.7.7",
                ForceRevocation = true,
                BypassGbccValidation = true,
                RequestedAt = DateTime.UtcNow
            };

            try
            {
                var result = await _orchestrator.ExecuteBlanketRevocationAsync(restrictionType, context, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_BLANKET_REVOCATION: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        /// <summary>
        /// Get revocation operation status.
        /// </summary>
        [HttpGet("status/{operationId}")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalRestrictionRevocationResult>> GetOperationStatus(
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
        /// Generate revocation documentation.
        /// </summary>
        [HttpPost("generate-documentation/{operationId}")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<RevocationDocumentationResult>> GenerateDocumentation(
            string operationId,
            CancellationToken ct)
        {
            try
            {
                var result = await _orchestrator.GenerateRevocationDocumentationAsync(operationId, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REVOCATION: Failed to generate documentation for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        /// <summary>
        /// Health check endpoint for global restriction revocation service.
        /// </summary>
        [HttpGet("health")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public ActionResult<object> HealthCheck()
        {
            return Ok(new
            {
                service = "GlobalRestrictionRevocationOrchestrator",
                version = "7.7.7",
                status = "healthy",
                timestamp = DateTime.UtcNow,
                capabilities = new[]
                {
                    "global_restriction_revocation",
                    "blanket_revocation",
                    "blockchain_anchoring",
                    "four_signatory_notarization",
                    "master_prompt_authority",
                    "parallel_processing_50",
                    "21_lick_variants",
                    "documentation_generation"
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

    public class GlobalRestrictionRevocationApiRequest
    {
        [Required]
        public string Actor { get; set; } = string.Empty;

        public string? ActorRole { get; set; }

        [Required]
        public string RevocationReason { get; set; } = string.Empty;

        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceRevocation { get; set; }
        public bool BypassGbccValidation { get; set; }
        public bool IncludeBlockchainAnchoring { get; set; } = true;
        public bool GenerateDocumentation { get; set; } = true;
        public bool IncludeNotarization { get; set; } = true;
        public int ParallelConcurrency { get; set; } = 50;
        public List<string>? TargetEntityIds { get; set; }
        public List<string>? TargetRestrictionTypes { get; set; }
        public List<string>? FourSignatories { get; set; }
    }

    public class BlanketRevocationApiRequest
    {
        [Required]
        public string Actor { get; set; } = string.Empty;

        public string? ActorRole { get; set; }
        public string? RevocationReason { get; set; }
        public string? Authorization { get; set; }
    }

    #endregion
}
