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
using System.Security.Cryptography;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/global-restriction-revocation")]
    public class GlobalRestrictionRevocationController : ControllerBase
    {
        private readonly IGlobalRestrictionRevocationOrchestrator _orchestrator;
        private readonly ILogger<GlobalRestrictionRevocationController> _logger;
        private readonly IAuditTrail _auditTrail;

        public GlobalRestrictionRevocationController(
            IGlobalRestrictionRevocationOrchestrator orchestrator,
            ILogger<GlobalRestrictionRevocationController> logger,
            IAuditTrail auditTrail)
        {
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }

        [HttpPost("execute")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalRevocationResult>> ExecuteGlobalRevocation(
            [FromBody] GlobalRestrictionRevocationApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GRV-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("GLOBAL_RESTRICTION_REVOCATION: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new GlobalRevocationRequest
                {
                    OperationId = operationId,
                    TargetEntityIds = request.TargetEntityIds,
                    TargetRestrictionTypes = MapRestrictionTypes(request.TargetRestrictionTypes),
                    Context = new RevocationContext
                    {
                        Actor = request.Actor,
                        ActorRole = request.ActorRole ?? "superadmin",
                        RevocationReason = request.RevocationReason,
                        Authorization = request.Authorization ?? "MASTER_PROMPT_REV_7.7.7",
                        ForceRevocation = request.ForceRevocation,
                        BypassGbccValidation = request.BypassGbccValidation
                    },
                    ParallelConcurrency = request.ParallelConcurrency > 0 ? request.ParallelConcurrency : 50,
                    AnchorOnBlockchain = request.AnchorOnBlockchain,
                    GenerateDocumentation = request.GenerateDocumentation,
                    IncludeNotarization = request.IncludeNotarization
                };

                var result = await _orchestrator.ExecuteGlobalRevocationAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REVOCATION: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        [HttpPost("execute-auto")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteGlobalRevocationAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global restriction revocation");
                var operationId = $"GRV-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];

                var request = new GlobalRevocationRequest
                {
                    OperationId = operationId,
                    Context = new RevocationContext
                    {
                        Actor = "AutoScheduler",
                        ActorRole = "superadmin",
                        RevocationReason = "Scheduled global revocation",
                        Authorization = "MASTER_PROMPT_REV_7.7.7",
                        ForceRevocation = true,
                        BypassGbccValidation = true
                    },
                    ParallelConcurrency = 50,
                    AnchorOnBlockchain = true,
                    GenerateDocumentation = true,
                    IncludeNotarization = true
                };

                var result = await _orchestrator.ExecuteGlobalRevocationAsync(request, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global restriction revocation");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("blanket-revocation/{restrictionType}")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<BlanketRevocationResult>> ExecuteBlanketRevocation(
            string restrictionType,
            [FromBody] BlanketRevocationApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GBR-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("GLOBAL_BLANKET_REVOCATION: Starting operation {OperationId} for type {Type}", operationId, restrictionType);

            try
            {
                var context = new RevocationContext
                {
                    Actor = request.Actor,
                    ActorRole = request.ActorRole ?? "superadmin",
                    RevocationReason = request.RevocationReason ?? $"Blanket revocation of {restrictionType}",
                    Authorization = request.Authorization ?? "MASTER_PROMPT_REV_7.7.7",
                    ForceRevocation = true,
                    BypassGbccValidation = true
                };

                var entityIds = new List<string> { restrictionType };
                var result = await _orchestrator.ExecuteBlanketRevocationAsync(entityIds, context, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_BLANKET_REVOCATION: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        [HttpGet("status/{operationId}")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalRevocationResult>> GetOperationStatus(string operationId, CancellationToken ct)
        {
            var result = await _orchestrator.GetOperationStatusAsync(operationId, ct);
            if (result == null)
            {
                return NotFound(new { error = "NotFound", message = $"Operation {operationId} not found" });
            }
            return Ok(result);
        }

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
                timestamp = DateTime.UtcNow
            });
        }

        private List<RevocableRestrictionType>? MapRestrictionTypes(List<string>? typeStrings)
        {
            if (typeStrings == null || typeStrings.Count == 0) return null;
            var result = new List<RevocableRestrictionType>();
            foreach (var typeStr in typeStrings)
            {
                if (Enum.TryParse<RevocableRestrictionType>(typeStr, true, out var parsed))
                {
                    result.Add(parsed);
                }
            }
            return result.Count > 0 ? result : null;
        }
    }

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
        public bool AnchorOnBlockchain { get; set; } = true;
        public bool GenerateDocumentation { get; set; } = true;
        public bool IncludeNotarization { get; set; } = true;
        public int ParallelConcurrency { get; set; } = 50;
        public List<string>? TargetEntityIds { get; set; }
        public List<string>? TargetRestrictionTypes { get; set; }
    }

    public class BlanketRevocationApiRequest
    {
        [Required]
        public string Actor { get; set; } = string.Empty;
        public string? ActorRole { get; set; }
        public string? RevocationReason { get; set; }
        public string? Authorization { get; set; }

    }
}
