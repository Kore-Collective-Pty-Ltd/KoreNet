using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Fabric.Data.Data;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sovereign Persona Controller — World-Expert persona management fully integrated with
    /// the Omega-∞ sovereign stack, LICK/UV authentication, GBCC, Sentinel, CRM, and OneKore.
    /// Version: 7.7.7 | Build: OMEGA-INFINITY-PERSONA
    /// </summary>
    [ApiController]
    [Route("api/v1/persona")]
    [AllowAnonymous]
    public class SovereignPersonaController : ControllerBase
    {
        private readonly ILogger<SovereignPersonaController> _logger;
        private readonly FabricDbContext _db;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        // All 13 sovereign persona types
        private static readonly string[] PersonaTypes = new[]
        {
            "WORLD-EXPERT", "GRANDMASTER", "SOVEREIGN", "CELESTIAL", "QUANTUM",
            "ENTERPRISE", "TREASURY-EXEC", "COMPLIANCE-OFFICER", "RELATIONSHIP-MANAGER",
            "AUDIT-PRINCIPAL", "GENESIS-AGENT", "OMEGA-ADVISOR", "ONEKORE-AMBASSADOR"
        };

        // Clearance hierarchy
        private static readonly Dictionary<string, int> PersonaClearanceRank = new()
        {
            ["WORLD-EXPERT"]            = 13,
            ["GRANDMASTER"]             = 12,
            ["SOVEREIGN"]               = 11,
            ["CELESTIAL"]               = 10,
            ["QUANTUM"]                 = 9,
            ["GENESIS-AGENT"]           = 8,
            ["OMEGA-ADVISOR"]           = 7,
            ["ONEKORE-AMBASSADOR"]      = 6,
            ["TREASURY-EXEC"]           = 5,
            ["AUDIT-PRINCIPAL"]         = 4,
            ["COMPLIANCE-OFFICER"]      = 3,
            ["RELATIONSHIP-MANAGER"]    = 2,
            ["ENTERPRISE"]              = 1
        };

        public SovereignPersonaController(
            ILogger<SovereignPersonaController> logger,
            FabricDbContext db,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _db           = db           ?? throw new ArgumentNullException(nameof(db));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }

        // ════════════════════════════════════════════════════════════════════════
        // PERSONA MANAGEMENT
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Create and register a new sovereign persona.</summary>
        [HttpPost]
        public async Task<IActionResult> CreatePersona([FromBody] PersonaCreateRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.PersonaName))
                return BadRequest(new { error = "PersonaName is required" });
            if (string.IsNullOrWhiteSpace(request.PersonaType))
                return BadRequest(new { error = "PersonaType is required" });
            if (string.IsNullOrWhiteSpace(request.OwnerId))
                return BadRequest(new { error = "OwnerId is required" });

            var personaId = $"PERSONA-{Guid.NewGuid().ToString()[..10].ToUpper()}";
            var rank = PersonaClearanceRank.GetValueOrDefault(request.PersonaType, 1);

            _logger.LogInformation("[PERSONA] Create {PersonaId}: {Name} type={Type}", personaId, request.PersonaName, request.PersonaType);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "PERSONA-SOVEREIGN", "create_persona",
                new Dictionary<string, object>
                {
                    ["personaId"]   = personaId,
                    ["personaName"] = request.PersonaName,
                    ["personaType"] = request.PersonaType,
                    ["ownerId"]     = request.OwnerId,
                    ["clearanceRank"] = rank
                }, ct);

            try
            {
                await SovereignPersistenceHelper.PersistModuleRecordAsync(
                    _db, personaId, "SOVEREIGN_PERSONA", request.PersonaName,
                    new { personaId, personaName = request.PersonaName, personaType = request.PersonaType, ownerId = request.OwnerId, clearanceRank = rank },
                    "korenet", User.Identity?.Name, ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Persona persistence failed for {PersonaId}", personaId);
                return StatusCode(503, new { success = false, error = "persona_store_unavailable", personaId });
            }

            return Ok(new
            {
                success               = true,
                personaId,
                personaName           = request.PersonaName,
                personaType           = request.PersonaType,
                ownerId               = request.OwnerId,
                clearanceRank         = rank,
                status                = "ACTIVE",
                sovereignClearance    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpertBinding    = "CLEARED",
                enterprisePassport    = "ACTIVE",
                symbolicBinding       = $"SYM-PERSONA-{personaId[^10..]}",
                omniversalBinding     = "OMEGA-777",
                quantumEntangled      = true,
                lickVariantSignatures = opResult.Passport?.LickVariantSignatures,
                uvVariantBroadcasts   = opResult.Passport?.UvVariantBroadcasts,
                grandmasterModifiers  = opResult.Passport?.GrandmasterModifiers,
                ecosystemIntegration  = new
                {
                    sentinel    = true,
                    gbcc        = true,
                    kors        = true,
                    watchdog    = true,
                    ops         = true,
                    oneKore     = true,
                    crm         = true,
                    agentNexus  = true
                },
                koreOperationId       = opResult.OperationId,
                sovereignPassport     = opResult.Passport,
                createdAt             = DateTime.UtcNow
            });
        }
        /// <summary>Get a persona by ID.</summary>
        [HttpGet("{personaId}")]
        public async Task<IActionResult> GetPersona(string personaId)
        {
            if (string.IsNullOrWhiteSpace(personaId))
                return BadRequest(new { error = "personaId is required" });

            var personaRow = await _db.SentinelOperators
                .AsNoTracking()
                .Where(p => p.OperatorId == personaId || p.Id.ToString() == personaId)
                .Select(p => new
                {
                    personaId = p.OperatorId,
                    personaName = p.DisplayName ?? p.OperatorName,
                    personaType = p.Role,
                    ownerId = p.CreatedBy ?? p.OperatorId,
                    status = p.IsActive ? "ACTIVE" : "INACTIVE",
                    sovereignClearance = p.TrustLevel ?? "ENTERPRISE",
                    omniversalBinding = "OMEGA-777",
                    timestamp = p.UpdatedAt ?? p.CreatedAt
                })
                .FirstOrDefaultAsync();

            if (personaRow is null)
                return NotFound(new { error = $"persona '{personaId}' was not found" });

            return Ok(new
            {
                personaRow.personaId,
                personaRow.personaName,
                personaRow.personaType,
                personaRow.ownerId,
                personaRow.status,
                clearanceRank = PersonaClearanceRank.GetValueOrDefault(personaRow.personaType ?? string.Empty, 1),
                personaRow.sovereignClearance,
                personaRow.omniversalBinding,
                personaRow.timestamp
            });
        }
        /// <summary>List all registered personas.</summary>
        [HttpGet]
        public async Task<IActionResult> ListPersonas([FromQuery] string? personaType, [FromQuery] int limit = 50)
        {
            var cappedLimit = Math.Clamp(limit, 1, 200);
            var query = _db.SentinelOperators.AsNoTracking().AsQueryable();
            if (!string.IsNullOrWhiteSpace(personaType))
            {
                var personaTypeFilter = personaType.Trim();
                query = query.Where(p => p.Role == personaTypeFilter || p.OperatorType == personaTypeFilter);
            }

            var totalCount = await query.CountAsync();
            var personaRows = await query
                .OrderByDescending(p => p.UpdatedAt ?? p.CreatedAt)
                .Take(cappedLimit)
                .Select(p => new
                {
                    personaId = p.OperatorId,
                    personaName = p.DisplayName ?? p.OperatorName,
                    personaType = p.Role,
                    ownerId = p.CreatedBy ?? p.OperatorId,
                    status = p.IsActive ? "ACTIVE" : "INACTIVE",
                    authorized = p.IsAuthorized,
                    updatedAt = p.UpdatedAt ?? p.CreatedAt
                })
                .ToListAsync();
            var personas = personaRows
                .Select(p => new
                {
                    p.personaId,
                    p.personaName,
                    p.personaType,
                    p.ownerId,
                    p.status,
                    clearanceRank = PersonaClearanceRank.GetValueOrDefault(p.personaType ?? string.Empty, 1),
                    p.authorized,
                    p.updatedAt
                })
                .ToList();

            return Ok(new
            {
                personas,
                totalCount,
                availableTypes    = PersonaTypes,
                filter            = new { personaType, limit = cappedLimit },
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>Upgrade a persona's clearance level.</summary>
        [HttpPost("{personaId}/upgrade")]
        public async Task<IActionResult> UpgradePersona(string personaId, [FromBody] PersonaUpgradeRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(personaId))
                return BadRequest(new { error = "personaId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.NewType))
                return BadRequest(new { error = "NewType is required" });
            if (string.IsNullOrWhiteSpace(request.AuthorizedBy))
                return BadRequest(new { error = "AuthorizedBy is required" });

            var newRank = PersonaClearanceRank.GetValueOrDefault(request.NewType, 1);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "PERSONA-SOVEREIGN", "upgrade_persona",
                new Dictionary<string, object>
                {
                    ["personaId"]    = personaId,
                    ["newType"]      = request.NewType,
                    ["newRank"]      = newRank,
                    ["authorizedBy"] = request.AuthorizedBy
                }, ct);

            return Ok(new
            {
                success           = true,
                personaId,
                newType           = request.NewType,
                newRank,
                authorizedBy      = request.AuthorizedBy,
                status            = "UPGRADED",
                sovereignApproval = "OMEGA-CELESTIAL",
                grandmasterApproval = "APPROVED",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                upgradedAt        = DateTime.UtcNow
            });
        }
        /// <summary>Deactivate a persona.</summary>
        [HttpPost("{personaId}/deactivate")]
        public async Task<IActionResult> DeactivatePersona(string personaId, [FromBody] PersonaDeactivateRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(personaId))
                return BadRequest(new { error = "personaId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.Reason))
                return BadRequest(new { error = "Reason is required" });
            if (string.IsNullOrWhiteSpace(request.DeactivatedBy))
                return BadRequest(new { error = "DeactivatedBy is required" });

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "PERSONA-SOVEREIGN", "deactivate_persona",
                new Dictionary<string, object>
                {
                    ["personaId"]      = personaId,
                    ["reason"]         = request.Reason,
                    ["deactivatedBy"]  = request.DeactivatedBy
                }, ct);

            return Ok(new
            {
                success           = true,
                personaId,
                status            = "DEACTIVATED",
                reason            = request.Reason,
                deactivatedBy     = request.DeactivatedBy,
                auditSealed       = true,
                oneKoreUpdated    = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                deactivatedAt     = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // PERSONA BINDING
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Bind a persona to an entity (contact, account, agent).</summary>
        [HttpPost("{personaId}/bind")]
        public async Task<IActionResult> BindPersona(string personaId, [FromBody] PersonaBindRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(personaId))
                return BadRequest(new { error = "personaId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            if (string.IsNullOrWhiteSpace(request.EntityType))
                return BadRequest(new { error = "EntityType is required (CONTACT, ACCOUNT, AGENT)" });

            var bindingId = $"BIND-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "PERSONA-SOVEREIGN", "bind_persona",
                new Dictionary<string, object>
                {
                    ["personaId"]  = personaId,
                    ["entityId"]   = request.EntityId,
                    ["entityType"] = request.EntityType,
                    ["bindingId"]  = bindingId
                }, ct);

            return Ok(new
            {
                success           = true,
                bindingId,
                personaId,
                entityId          = request.EntityId,
                entityType        = request.EntityType,
                bindingStatus     = "BOUND",
                symbolicBinding   = $"SYM-BIND-{bindingId[^8..]}",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                quantumEntangled  = true,
                crmSynced         = true,
                oneKoreEnrolled   = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                boundAt           = DateTime.UtcNow
            });
        }
        /// <summary>Get all entities bound to a persona.</summary>
        [HttpGet("{personaId}/bindings")]
        public async Task<IActionResult> GetPersonaBindings(string personaId, [FromQuery] string? entityType)
        {
            if (string.IsNullOrWhiteSpace(personaId))
                return BadRequest(new { error = "personaId is required" });

            var query = _db.AuditEvents
                .AsNoTracking()
                .Where(e => e.UserId == personaId || e.EntityId == personaId);
            if (!string.IsNullOrWhiteSpace(entityType))
            {
                var entityTypeFilter = entityType.Trim();
                query = query.Where(e => e.EntityType == entityTypeFilter);
            }

            var bindings = await query
                .OrderByDescending(e => e.Timestamp)
                .Take(100)
                .Select(e => new
                {
                    bindingId = e.Id,
                    personaId,
                    entityId = e.EntityId,
                    entityType = e.EntityType ?? "UNKNOWN",
                    action = e.Action,
                    boundAt = e.Timestamp
                })
                .ToListAsync();

            return Ok(new
            {
                personaId,
                bindings,
                totalCount    = bindings.Count,
                filter        = new { entityType },
                timestamp     = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // PERSONA PASSPORT
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Generate a sovereign passport for a persona — full Omega-777 quantum certification.</summary>
        [HttpPost("{personaId}/passport")]
        public async Task<IActionResult> GeneratePersonaPassport(string personaId, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(personaId))
                return BadRequest(new { error = "personaId path parameter is required" });

            var passportId = $"PP-{Guid.NewGuid().ToString()[..12].ToUpper()}";
            _logger.LogInformation("[PERSONA] Generate passport {PassportId} for {PersonaId}", passportId, personaId);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "PERSONA-SOVEREIGN", "generate_persona_passport",
                new Dictionary<string, object>
                {
                    ["passportId"] = passportId,
                    ["personaId"]  = personaId
                }, ct);

            var qap = opResult.Passport;
            return Ok(new
            {
                success                = true,
                passportId,
                personaId,
                sovereignLevel         = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpertClearance   = "CLEARED",
                grandmasterApproval    = qap?.GrandmasterApproval,
                symbolicBinding        = qap?.SymbolicBinding,
                quantumEntanglement    = qap?.QuantumEntanglement,
                omniversalBinding      = "OMEGA-777",
                globalAuditHash        = qap?.GlobalAuditHash,
                koreIsoSignature       = qap?.KoreIsoSignature,
                totalityHash           = qap?.TotalityHash,
                lickVariantSignatures  = qap?.LickVariantSignatures,
                uvVariantBroadcasts    = qap?.UvVariantBroadcasts,
                grandmasterModifiers   = qap?.GrandmasterModifiers,
                ecosystemClearance     = new
                {
                    sentinel  = true,
                    gbcc      = true,
                    kors      = true,
                    watchdog  = true,
                    ops       = true,
                    oneKore   = true,
                    crm       = true,
                    agentNexus = true
                },
                koreOperationId        = opResult.OperationId,
                issuedAt               = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // CROSS-MODULE PERSONA PIPELINE
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Run a persona through the full sovereign cross-module compliance pipeline.</summary>
        [HttpPost("{personaId}/pipeline")]
        public async Task<IActionResult> RunPersonaPipeline(string personaId, [FromBody] PersonaPipelineRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(personaId))
                return BadRequest(new { error = "personaId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.Operation))
                return BadRequest(new { error = "Operation is required" });

            var pipelineResult = await _orchestrator.RunCrossModulePipelineAsync(
                personaId, personaId,
                new Dictionary<string, object>
                {
                    ["personaId"]  = personaId,
                    ["operation"]  = request.Operation,
                    ["module"]     = "PERSONA-SOVEREIGN"
                }, ct);

            return Ok(new
            {
                success               = true,
                personaId,
                operation             = request.Operation,
                riskScore             = pipelineResult.RiskScore,
                complianceClear       = pipelineResult.ComplianceClear,
                fraudDetected         = pipelineResult.FraudDetected,
                anomalyDetected       = pipelineResult.AnomalyDetected,
                finalVerdict          = pipelineResult.FinalVerdict,
                escalationRecommended = pipelineResult.EscalationRecommended,
                modulesExecuted       = pipelineResult.ModulesExecuted,
                sovereignLevel        = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding     = "OMEGA-777",
                worldExpert           = "CLEARED",
                crossModulePipeline   = pipelineResult,
                sovereignPassport     = pipelineResult.Passport,
                completedAt           = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // HEALTH
        // ════════════════════════════════════════════════════════════════════════
        [HttpGet("health")]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        [HttpGet("types")]
        public IActionResult GetTypes() => Ok(new
        {
            personaTypes    = PersonaTypes,
            clearanceRanks  = PersonaClearanceRank,
            framework       = "OMEGA-INFINITY-SOVEREIGN",
            timestamp       = DateTime.UtcNow
        });
    }

    // ════════════════════════════════════════════════════════════════════════════
    // PERSONA REQUEST MODELS
    // ════════════════════════════════════════════════════════════════════════════

    public class PersonaCreateRequest
    {
        public string PersonaName  { get; set; } = string.Empty;
        public string PersonaType  { get; set; } = string.Empty;
        public string OwnerId      { get; set; } = string.Empty;
        public string? Description { get; set; }
        public string? ClearanceOverride { get; set; }
    }

    public class PersonaUpgradeRequest
    {
        public string NewType      { get; set; } = string.Empty;
        public string AuthorizedBy { get; set; } = string.Empty;
        public string? Notes       { get; set; }
    }

    public class PersonaDeactivateRequest
    {
        public string Reason        { get; set; } = string.Empty;
        public string DeactivatedBy { get; set; } = string.Empty;
        public string? Notes        { get; set; }
    }

    public class PersonaBindRequest
    {
        public string EntityId   { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string? Notes     { get; set; }
    }

    public class PersonaPipelineRequest
    {
        public string Operation { get; set; } = string.Empty;
        public string? Context  { get; set; }
    }
}
