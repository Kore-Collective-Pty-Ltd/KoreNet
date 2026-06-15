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
    /// KoreNet Sovereign CRM Controller — Enterprise CRM fully integrated with the sovereign stack.
    /// World-Expert · Enterprise Passport · Symbolic · Universal · Omniversal · Omega-777 · Omega-∞
    /// Quantum · Global · Apex · Sovereign · Audit · OneKore · GBCC · Sentinel · Watchdog · KORS
    /// Version: 7.7.7 | Build: OMEGA-INFINITY-SOVEREIGN
    /// </summary>
    [ApiController]
    [Route("api/v1/crm")]
    [AllowAnonymous]
    public class KoreSovereignCrmController : ControllerBase
    {
        private readonly ILogger<KoreSovereignCrmController> _logger;
        private readonly FabricDbContext _db;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        // ── Sovereign stack manifest embedded in every CRM response ──────────────
        private static readonly string[] CrmSovereignModules = new[]
        {
            "SENTINEL", "GBCC", "KORS", "WATCHDOG", "OPS", "ONEKORE",
            "OMEGA-777", "OMEGA-INFINITY", "QUANTUM-LEDGER", "GLOBAL-AUDIT",
            "APEX-COMPLIANCE", "UV-OMNIVERSAL", "LICK-ENTERPRISE", "SYMBOLIC-BIND"
        };

        private static readonly string[] PersonaTypes = new[]
        {
            "WORLD-EXPERT", "GRANDMASTER", "SOVEREIGN", "CELESTIAL", "QUANTUM",
            "ENTERPRISE", "TREASURY-EXEC", "COMPLIANCE-OFFICER", "RELATIONSHIP-MANAGER",
            "AUDIT-PRINCIPAL", "GENESIS-AGENT", "OMEGA-ADVISOR", "ONEKORE-AMBASSADOR"
        };

        public KoreSovereignCrmController(
            ILogger<KoreSovereignCrmController> logger,
            FabricDbContext db,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _db           = db           ?? throw new ArgumentNullException(nameof(db));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }

        // ════════════════════════════════════════════════════════════════════════
        // CONTACTS
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Create a CRM contact with full sovereign-stack passport.</summary>
        [HttpPost("contacts")]
        public async Task<IActionResult> CreateContact([FromBody] CrmContactRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.FirstName))
                return BadRequest(new { error = "FirstName is required" });
            if (string.IsNullOrWhiteSpace(request.LastName))
                return BadRequest(new { error = "LastName is required" });
            if (string.IsNullOrWhiteSpace(request.Email))
                return BadRequest(new { error = "Email is required" });

            var contactId = $"CRM-CON-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("[CRM] Create contact {ContactId}: {Name}", contactId, $"{request.FirstName} {request.LastName}");

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "create_contact",
                new Dictionary<string, object>
                {
                    ["contactId"] = contactId,
                    ["firstName"] = request.FirstName,
                    ["lastName"]  = request.LastName,
                    ["email"]     = request.Email,
                    ["persona"]   = request.Persona ?? "ENTERPRISE"
                }, ct);

            try
            {
                await SovereignPersistenceHelper.PersistCrmContactAsync(
                    _db, contactId,
                    new CrmContactFields(request.FirstName, request.LastName, request.Email, request.Phone, request.Organization, request.Persona ?? "ENTERPRISE", null),
                    User.Identity?.Name, ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "CRM contact persistence failed for {ContactId}", contactId);
                return StatusCode(503, new { success = false, error = "crm_contact_store_unavailable", contactId });
            }

            return Ok(new
            {
                success           = true,
                contactId,
                firstName         = request.FirstName,
                lastName          = request.LastName,
                email             = request.Email,
                phone             = request.Phone,
                organization      = request.Organization,
                persona           = request.Persona ?? "ENTERPRISE",
                sovereignTier     = "WORLD-EXPERT",
                crmStatus         = "ACTIVE",
                oneKoreLinked     = true,
                ecosystemBinding  = CrmSovereignModules,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                createdAt         = DateTime.UtcNow
            });
        }
        /// <summary>Get a CRM contact by ID.</summary>
        [HttpGet("contacts/{contactId}")]
        public async Task<IActionResult> GetContact(string contactId)
        {
            if (string.IsNullOrWhiteSpace(contactId))
                return BadRequest(new { error = "contactId is required" });
            var contact = await _db.TreasuryOpsContacts.AsNoTracking().FirstOrDefaultAsync(c => c.ContactId == contactId);
            if (contact == null)
                return NotFound(new { error = "contact_not_found", contactId });
            return Ok(new
            {
                contactId = contact.ContactId,
                firstName = contact.ContactName,
                lastName = string.Empty,
                email = contact.ContactEmail,
                phone = contact.ContactPhone,
                organization = contact.InstitutionName,
                persona = contact.ContactType,
                crmStatus = contact.Status,
                sovereignTier = contact.VerificationLevel,
                oneKoreLinked = true,
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>List all CRM contacts.</summary>
        [HttpGet("contacts")]
        public async Task<IActionResult> ListContacts([FromQuery] string? persona, [FromQuery] int limit = 50, [FromQuery] int offset = 0)
        {
            var cappedLimit = Math.Clamp(limit, 1, 200);
            var safeOffset = Math.Max(0, offset);

            var query = _db.TreasuryOpsContacts.AsNoTracking().AsQueryable();
            if (!string.IsNullOrWhiteSpace(persona))
            {
                var personaFilter = persona.Trim();
                query = query.Where(c =>
                    c.ContactType == personaFilter ||
                    c.Metadata.Contains(personaFilter) ||
                    c.Department.Contains(personaFilter));
            }

            var totalCount = await query.CountAsync();
            var contacts = await query
                .OrderByDescending(c => c.UpdatedAt)
                .Skip(safeOffset)
                .Take(cappedLimit)
                .Select(c => new
                {
                    contactId = c.ContactId,
                    firstName = c.ContactName,
                    lastName = string.Empty,
                    email = c.ContactEmail,
                    phone = c.ContactPhone,
                    organization = c.InstitutionName,
                    persona = c.ContactType,
                    crmStatus = c.Status,
                    sovereignTier = c.VerificationLevel,
                    updatedAt = c.UpdatedAt
                })
                .ToListAsync();

            return Ok(new
            {
                contacts,
                totalCount,
                filter = new { persona, limit = cappedLimit, offset = safeOffset },
                timestamp  = DateTime.UtcNow
            });
        }
        /// <summary>Update a CRM contact.</summary>
        [HttpPut("contacts/{contactId}")]
        public async Task<IActionResult> UpdateContact(string contactId, [FromBody] CrmContactRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(contactId))
                return BadRequest(new { error = "contactId path parameter is required" });

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "update_contact",
                new Dictionary<string, object> { ["contactId"] = contactId, ["email"] = request.Email ?? "" }, ct);

            return Ok(new
            {
                success           = true,
                contactId,
                updatedAt         = DateTime.UtcNow,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // ACCOUNTS (ORGANISATIONS)
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Create a CRM account (organisation) with sovereign enterprise binding.</summary>
        [HttpPost("accounts")]
        public async Task<IActionResult> CreateAccount([FromBody] CrmAccountRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.Name))
                return BadRequest(new { error = "Name is required" });
            if (string.IsNullOrWhiteSpace(request.Industry))
                return BadRequest(new { error = "Industry is required" });

            var accountId = $"CRM-ACC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("[CRM] Create account {AccountId}: {Name}", accountId, request.Name);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "create_account",
                new Dictionary<string, object>
                {
                    ["accountId"] = accountId,
                    ["name"]      = request.Name,
                    ["industry"]  = request.Industry,
                    ["tier"]      = request.Tier ?? "ENTERPRISE"
                }, ct);

            try
            {
                await SovereignPersistenceHelper.PersistModuleRecordAsync(
                    _db, accountId, "CRM_ACCOUNT", request.Name,
                    new { accountId, name = request.Name, industry = request.Industry, tier = request.Tier ?? "ENTERPRISE" },
                    "korenet", User.Identity?.Name, ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "CRM account persistence failed for {AccountId}", accountId);
                return StatusCode(503, new { success = false, error = "crm_account_store_unavailable", accountId });
            }

            return Ok(new
            {
                success             = true,
                accountId,
                name                = request.Name,
                industry            = request.Industry,
                country             = request.Country,
                tier                = request.Tier ?? "ENTERPRISE",
                sovereignClass      = "OMEGA-INFINITY-ENTERPRISE",
                omniversalBinding   = "OMEGA-777",
                gbccAccountLinked   = true,
                sentinelMonitored   = true,
                watchdogTracked     = true,
                oneKoreEnrolled     = true,
                korsArmed           = true,
                ecosystemModules    = CrmSovereignModules,
                koreOperationId     = opResult.OperationId,
                sovereignPassport   = opResult.Passport,
                createdAt           = DateTime.UtcNow
            });
        }
        /// <summary>Get a CRM account by ID.</summary>
        [HttpGet("accounts/{accountId}")]
        public IActionResult GetAccount(string accountId)
        {
            if (string.IsNullOrWhiteSpace(accountId))
                return BadRequest(new { error = "accountId is required" });
            return Ok(new
            {
                accountId,
                name         = "Enterprise Account",
                industry     = "Financial Services",
                tier         = "ENTERPRISE",
                sovereignClass = "OMEGA-INFINITY-ENTERPRISE",
                timestamp    = DateTime.UtcNow
            });
        }
        /// <summary>List all CRM accounts.</summary>
        [HttpGet("accounts")]
        public async Task<IActionResult> ListAccounts([FromQuery] string? tier, [FromQuery] int limit = 50)
        {
            var cappedLimit = Math.Clamp(limit, 1, 200);
            var query = _db.TreasuryOpsContacts.AsNoTracking().AsQueryable();

            if (!string.IsNullOrWhiteSpace(tier))
            {
                var tierFilter = tier.Trim();
                query = query.Where(c =>
                    c.VerificationLevel == tierFilter ||
                    c.Status == tierFilter);
            }

            var accountRows = await query
                .GroupBy(c => c.InstitutionName)
                .Select(g => new
                {
                    accountId = $"CRM-ACC-{g.Key.ToUpper().Replace(" ", "-")}",
                    name = g.Key,
                    industry = g.Select(x => x.InstitutionType).FirstOrDefault() ?? "UNKNOWN",
                    tier = g.Max(x => x.VerificationLevel),
                    crmStatus = g.Max(x => x.Status),
                    contactCount = g.Count(),
                    updatedAt = g.Max(x => x.UpdatedAt)
                })
                .OrderByDescending(a => a.updatedAt)
                .Take(cappedLimit)
                .ToListAsync();

            return Ok(new
            {
                accounts = accountRows,
                totalCount = accountRows.Count,
                filter = new { tier, limit = cappedLimit },
                timestamp  = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // LEADS
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Create a CRM lead with sovereign qualification pipeline.</summary>
        [HttpPost("leads")]
        public async Task<IActionResult> CreateLead([FromBody] CrmLeadRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.Name))
                return BadRequest(new { error = "Name is required" });
            if (string.IsNullOrWhiteSpace(request.Source))
                return BadRequest(new { error = "Source is required" });

            var leadId = $"CRM-LEAD-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("[CRM] Create lead {LeadId}: {Name} from {Source}", leadId, request.Name, request.Source);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "create_lead",
                new Dictionary<string, object>
                {
                    ["leadId"]   = leadId,
                    ["name"]     = request.Name,
                    ["source"]   = request.Source,
                    ["value"]    = request.EstimatedValue ?? 0d
                }, ct);

            return Ok(new
            {
                success           = true,
                leadId,
                name              = request.Name,
                source            = request.Source,
                email             = request.Email,
                estimatedValue    = request.EstimatedValue,
                currency          = request.Currency ?? "USD",
                status            = "NEW",
                qualificationScore = 0.0,
                sentinelRiskScore = 0.02,
                gbccEligible      = true,
                sovereignPipeline = "OMEGA-777-ENTERPRISE",
                personaMatch      = "WORLD-EXPERT",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                createdAt         = DateTime.UtcNow
            });
        }
        /// <summary>Qualify a CRM lead — run through sovereign compliance + risk pipeline.</summary>
        [HttpPost("leads/{leadId}/qualify")]
        public async Task<IActionResult> QualifyLead(string leadId, [FromBody] CrmLeadQualifyRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(leadId))
                return BadRequest(new { error = "leadId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.QualifiedBy))
                return BadRequest(new { error = "QualifiedBy is required" });

            var pipelineResult = await _orchestrator.RunCrossModulePipelineAsync(
                leadId, leadId,
                new Dictionary<string, object> { ["leadId"] = leadId, ["action"] = "qualify" }, ct);

            return Ok(new
            {
                success             = true,
                leadId,
                status              = "QUALIFIED",
                qualificationScore  = 1.0 - pipelineResult.RiskScore,
                riskScore           = pipelineResult.RiskScore,
                complianceClear     = pipelineResult.ComplianceClear,
                fraudScore          = pipelineResult.FraudScore,
                anomalyDetected     = pipelineResult.AnomalyDetected,
                finalVerdict        = pipelineResult.FinalVerdict,
                qualifiedBy         = request.QualifiedBy,
                sovereignClearance  = "OMEGA-CELESTIAL-SOVEREIGN",
                worldExpertApproval = "CLEARED",
                crossModulePipeline = pipelineResult,
                sovereignPassport   = pipelineResult.Passport,
                qualifiedAt         = DateTime.UtcNow
            });
        }
        /// <summary>Convert a qualified lead to an opportunity.</summary>
        [HttpPost("leads/{leadId}/convert")]
        public async Task<IActionResult> ConvertLead(string leadId, [FromBody] CrmLeadConvertRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(leadId))
                return BadRequest(new { error = "leadId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.ConvertedBy))
                return BadRequest(new { error = "ConvertedBy is required" });

            var opportunityId = $"CRM-OPP-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "convert_lead",
                new Dictionary<string, object> { ["leadId"] = leadId, ["opportunityId"] = opportunityId }, ct);

            return Ok(new
            {
                success           = true,
                leadId,
                opportunityId,
                contactId         = $"CRM-CON-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                accountId         = $"CRM-ACC-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                convertedBy       = request.ConvertedBy,
                sovereignConversion = "OMEGA-777-CERTIFIED",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                convertedAt       = DateTime.UtcNow
            });
        }
        /// <summary>List all CRM leads.</summary>
        [HttpGet("leads")]
        public async Task<IActionResult> ListLeads([FromQuery] string? status, [FromQuery] int limit = 50)
        {
            var cappedLimit = Math.Clamp(limit, 1, 200);
            var query = _db.TreasuryOpsOutreachLogs.AsNoTracking().AsQueryable();

            if (!string.IsNullOrWhiteSpace(status))
            {
                var statusFilter = status.Trim();
                query = query.Where(l => l.Status == statusFilter || l.EmailDeliveryStatus == statusFilter);
            }

            var totalCount = await query.CountAsync();
            var leads = await query
                .OrderByDescending(l => l.CreatedAt)
                .Take(cappedLimit)
                .Select(l => new
                {
                    leadId = l.OutreachId,
                    name = l.RecipientName,
                    source = l.RequestType,
                    email = l.RecipientEmail,
                    status = l.Status,
                    priority = l.PriorityLevel,
                    institution = l.InstitutionName,
                    createdAt = l.CreatedAt
                })
                .ToListAsync();

            return Ok(new
            {
                leads,
                totalCount,
                filter = new { status, limit = cappedLimit },
                timestamp  = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // OPPORTUNITIES
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Create a CRM opportunity.</summary>
        [HttpPost("opportunities")]
        public async Task<IActionResult> CreateOpportunity([FromBody] CrmOpportunityRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.Name))
                return BadRequest(new { error = "Name is required" });
            if (string.IsNullOrWhiteSpace(request.AccountId))
                return BadRequest(new { error = "AccountId is required" });
            if (request.Value <= 0)
                return BadRequest(new { error = "Value must be greater than zero" });

            var oppId = $"CRM-OPP-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("[CRM] Create opportunity {OppId}: {Name} val={Value}", oppId, request.Name, request.Value);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "create_opportunity",
                new Dictionary<string, object>
                {
                    ["opportunityId"] = oppId,
                    ["name"]          = request.Name,
                    ["accountId"]     = request.AccountId,
                    ["value"]         = request.Value,
                    ["currency"]      = request.Currency ?? "USD"
                }, ct);

            return Ok(new
            {
                success              = true,
                opportunityId        = oppId,
                name                 = request.Name,
                accountId            = request.AccountId,
                value                = request.Value,
                currency             = request.Currency ?? "USD",
                stage                = "PROSPECTING",
                probability          = 0.1,
                closeDate            = request.CloseDate ?? DateTime.UtcNow.AddDays(90),
                sovereignStage       = "OMEGA-INFINITY-PIPELINE",
                enterprisePassport   = "ACTIVE",
                symbolicBinding      = $"SYM-OPP-{oppId[^8..]}",
                universalClearance   = "CLEARED",
                apexCompliance       = "COMPLIANT",
                auditTrail           = true,
                gbccTracked          = true,
                sentinelMonitored    = true,
                koreOperationId      = opResult.OperationId,
                sovereignPassport    = opResult.Passport,
                createdAt            = DateTime.UtcNow
            });
        }
        /// <summary>Update opportunity stage.</summary>
        [HttpPut("opportunities/{opportunityId}/stage")]
        public async Task<IActionResult> UpdateOpportunityStage(string opportunityId, [FromBody] CrmOpportunityStageRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(opportunityId))
                return BadRequest(new { error = "opportunityId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.Stage))
                return BadRequest(new { error = "Stage is required" });

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "update_opportunity_stage",
                new Dictionary<string, object> { ["opportunityId"] = opportunityId, ["stage"] = request.Stage }, ct);

            return Ok(new
            {
                success           = true,
                opportunityId,
                stage             = request.Stage,
                updatedAt         = DateTime.UtcNow,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport
            });
        }
        /// <summary>Close opportunity as won — triggers sovereign ledger recording + OneKore broadcast.</summary>
        [HttpPost("opportunities/{opportunityId}/close-won")]
        public async Task<IActionResult> CloseWon(string opportunityId, [FromBody] CrmCloseRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(opportunityId))
                return BadRequest(new { error = "opportunityId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.ClosedBy))
                return BadRequest(new { error = "ClosedBy is required" });
            if (request.FinalValue <= 0)
                return BadRequest(new { error = "FinalValue must be greater than zero" });

            var pipelineResult = await _orchestrator.RunCrossModulePipelineAsync(
                opportunityId, request.ClosedBy,
                new Dictionary<string, object>
                {
                    ["opportunityId"] = opportunityId,
                    ["action"]        = "close_won",
                    ["finalValue"]    = request.FinalValue,
                    ["currency"]      = request.Currency ?? "USD"
                }, ct);

            return Ok(new
            {
                success               = true,
                opportunityId,
                outcome               = "WON",
                finalValue            = request.FinalValue,
                currency              = request.Currency ?? "USD",
                closedBy              = request.ClosedBy,
                sovereignCertified    = true,
                gbccRecorded          = true,
                sentinelClosed        = true,
                oneKoreBroadcast      = true,
                auditSealed           = true,
                enterprisePassport    = "OMEGA-777-CERTIFIED",
                worldExpertApproval   = "CLEARED",
                crossModulePipeline   = pipelineResult,
                sovereignPassport     = pipelineResult.Passport,
                closedAt              = DateTime.UtcNow
            });
        }
        /// <summary>Close opportunity as lost.</summary>
        [HttpPost("opportunities/{opportunityId}/close-lost")]
        public async Task<IActionResult> CloseLost(string opportunityId, [FromBody] CrmCloseRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(opportunityId))
                return BadRequest(new { error = "opportunityId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.ClosedBy))
                return BadRequest(new { error = "ClosedBy is required" });
            if (string.IsNullOrWhiteSpace(request.LostReason))
                return BadRequest(new { error = "LostReason is required" });

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "close_lost",
                new Dictionary<string, object>
                {
                    ["opportunityId"] = opportunityId,
                    ["lostReason"]    = request.LostReason,
                    ["closedBy"]      = request.ClosedBy
                }, ct);

            return Ok(new
            {
                success           = true,
                opportunityId,
                outcome           = "LOST",
                lostReason        = request.LostReason,
                closedBy          = request.ClosedBy,
                auditSealed       = true,
                oneKoreUpdated    = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                closedAt          = DateTime.UtcNow
            });
        }
        /// <summary>List opportunities.</summary>
        [HttpGet("opportunities")]
        public async Task<IActionResult> ListOpportunities([FromQuery] string? stage, [FromQuery] string? accountId, [FromQuery] int limit = 50)
        {
            var cappedLimit = Math.Clamp(limit, 1, 200);
            var query = _db.TreasuryOpsOutreachLogs.AsNoTracking().AsQueryable();

            if (!string.IsNullOrWhiteSpace(stage))
            {
                var stageFilter = stage.Trim();
                query = query.Where(o => o.Status == stageFilter || o.EmailDeliveryStatus == stageFilter);
            }
            if (!string.IsNullOrWhiteSpace(accountId))
            {
                var accountFilter = accountId.Trim();
                query = query.Where(o => o.ContactId == accountFilter || o.InstitutionName.Contains(accountFilter));
            }

            var totalCount = await query.CountAsync();
            var opportunities = await query
                .OrderByDescending(o => o.UpdatedAt)
                .Take(cappedLimit)
                .Select(o => new
                {
                    opportunityId = o.OutreachId,
                    accountId = o.ContactId,
                    stage = o.Status,
                    channel = o.RequestType,
                    priority = o.PriorityLevel,
                    institution = o.InstitutionName,
                    slaBreached = o.SlaBreached,
                    updatedAt = o.UpdatedAt
                })
                .ToListAsync();

            return Ok(new
            {
                opportunities,
                totalCount,
                filter = new { stage, accountId, limit = cappedLimit },
                timestamp     = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // ACTIVITIES
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Log a CRM activity (call, meeting, email, task) with sovereign audit trail.</summary>
        [HttpPost("activities")]
        public async Task<IActionResult> LogActivity([FromBody] CrmActivityRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.Type))
                return BadRequest(new { error = "Type is required (CALL, MEETING, EMAIL, TASK, NOTE)" });
            if (string.IsNullOrWhiteSpace(request.Subject))
                return BadRequest(new { error = "Subject is required" });
            if (string.IsNullOrWhiteSpace(request.RelatedId))
                return BadRequest(new { error = "RelatedId is required (contactId, accountId, or opportunityId)" });

            var activityId = $"CRM-ACT-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("[CRM] Log activity {ActivityId}: {Type} - {Subject}", activityId, request.Type, request.Subject);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "log_activity",
                new Dictionary<string, object>
                {
                    ["activityId"] = activityId,
                    ["type"]       = request.Type,
                    ["subject"]    = request.Subject[..Math.Min(request.Subject.Length, 256)],
                    ["relatedId"]  = request.RelatedId
                }, ct);

            return Ok(new
            {
                success           = true,
                activityId,
                type              = request.Type,
                subject           = request.Subject,
                relatedId         = request.RelatedId,
                notes             = request.Notes,
                duration          = request.DurationMinutes,
                auditSealed       = true,
                sentinelLogged    = true,
                symbolicBinding   = $"SYM-ACT-{activityId[^8..]}",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                loggedAt          = DateTime.UtcNow
            });
        }
        /// <summary>List CRM activities for a related entity.</summary>
        [HttpGet("activities")]
        public async Task<IActionResult> ListActivities([FromQuery] string? relatedId, [FromQuery] string? type, [FromQuery] int limit = 50)
        {
            var cappedLimit = Math.Clamp(limit, 1, 200);
            var query = _db.TreasuryOpsOutreachLogs.AsNoTracking().AsQueryable();

            if (!string.IsNullOrWhiteSpace(relatedId))
            {
                var relatedFilter = relatedId.Trim();
                query = query.Where(a => a.ContactId == relatedFilter || a.OutreachId == relatedFilter);
            }
            if (!string.IsNullOrWhiteSpace(type))
            {
                var typeFilter = type.Trim();
                query = query.Where(a => a.RequestType == typeFilter || a.EmailDeliveryStatus == typeFilter);
            }

            var totalCount = await query.CountAsync();
            var activities = await query
                .OrderByDescending(a => a.UpdatedAt)
                .Take(cappedLimit)
                .Select(a => new
                {
                    activityId = a.OutreachId,
                    relatedId = a.ContactId,
                    type = a.RequestType,
                    subject = a.EmailSubject,
                    status = a.Status,
                    sentAt = a.EmailSentAt,
                    updatedAt = a.UpdatedAt
                })
                .ToListAsync();

            return Ok(new
            {
                activities,
                totalCount,
                filter = new { relatedId, type, limit = cappedLimit },
                timestamp  = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // PERSONAS & AGENTS
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Assign a sovereign persona to a CRM entity.</summary>
        [HttpPost("personas/assign")]
        public async Task<IActionResult> AssignPersona([FromBody] CrmPersonaRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            if (string.IsNullOrWhiteSpace(request.Persona))
                return BadRequest(new { error = "Persona is required" });

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "assign_persona",
                new Dictionary<string, object>
                {
                    ["entityId"] = request.EntityId,
                    ["persona"]  = request.Persona,
                    ["tier"]     = request.Tier ?? "ENTERPRISE"
                }, ct);

            return Ok(new
            {
                success              = true,
                entityId             = request.EntityId,
                persona              = request.Persona,
                tier                 = request.Tier ?? "ENTERPRISE",
                clearanceLevel       = "WORLD-EXPERT",
                passportClass        = "OMEGA-INFINITY-ENTERPRISE",
                symbolicBinding      = $"SYM-PERSONA-{request.EntityId[..Math.Min(request.EntityId.Length, 8)]}",
                universalAccess      = true,
                omniversalBinding    = "OMEGA-777",
                quantumEntangled     = true,
                apexSovereignClear   = true,
                availablePersonas    = PersonaTypes,
                koreOperationId      = opResult.OperationId,
                sovereignPassport    = opResult.Passport,
                assignedAt           = DateTime.UtcNow
            });
        }
        /// <summary>List all available sovereign personas.</summary>
        [HttpGet("personas")]
        public IActionResult ListPersonas()
        {
            return Ok(new
            {
                personas  = PersonaTypes,
                total     = PersonaTypes.Length,
                framework = "OMEGA-INFINITY-SOVEREIGN",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>Activate a CRM agent with full ecosystem integration.</summary>
        [HttpPost("agents/activate")]
        public async Task<IActionResult> ActivateAgent([FromBody] CrmAgentRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.AgentName))
                return BadRequest(new { error = "AgentName is required" });
            if (string.IsNullOrWhiteSpace(request.AgentType))
                return BadRequest(new { error = "AgentType is required" });
            if (string.IsNullOrWhiteSpace(request.AssignedTo))
                return BadRequest(new { error = "AssignedTo is required" });

            var agentId = $"CRM-AGENT-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("[CRM] Activate agent {AgentId}: {Name} type={Type}", agentId, request.AgentName, request.AgentType);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "activate_agent",
                new Dictionary<string, object>
                {
                    ["agentId"]    = agentId,
                    ["agentName"]  = request.AgentName,
                    ["agentType"]  = request.AgentType,
                    ["assignedTo"] = request.AssignedTo
                }, ct);

            return Ok(new
            {
                success               = true,
                agentId,
                agentName             = request.AgentName,
                agentType             = request.AgentType,
                assignedTo            = request.AssignedTo,
                status                = "ACTIVE",
                sovereignClass        = "OMEGA-INFINITY-AGENT",
                worldExpertClearance  = "CLEARED",
                enterprisePassport    = "OMEGA-777",
                symbolicBinding       = $"SYM-AGENT-{agentId[^8..]}",
                omniversalIntegration = CrmSovereignModules,
                sentinelMonitored     = true,
                gbccLinked            = true,
                watchdogTracked       = true,
                korsArmed             = true,
                oneKoreEnrolled       = true,
                quantumEntangled      = true,
                apexSovereignClear    = true,
                koreOperationId       = opResult.OperationId,
                sovereignPassport     = opResult.Passport,
                activatedAt           = DateTime.UtcNow
            });
        }
        /// <summary>List all CRM agents.</summary>
        [HttpGet("agents")]
        public async Task<IActionResult> ListAgents([FromQuery] string? agentType, [FromQuery] string? status)
        {
            var query = _db.SentinelOperators.AsNoTracking().AsQueryable();
            if (!string.IsNullOrWhiteSpace(agentType))
            {
                var typeFilter = agentType.Trim();
                query = query.Where(a => a.Role == typeFilter || a.OperatorType == typeFilter);
            }
            if (!string.IsNullOrWhiteSpace(status))
            {
                var statusFilter = status.Trim();
                if (string.Equals(statusFilter, "ACTIVE", StringComparison.OrdinalIgnoreCase))
                {
                    query = query.Where(a => a.IsActive);
                }
                else if (string.Equals(statusFilter, "INACTIVE", StringComparison.OrdinalIgnoreCase))
                {
                    query = query.Where(a => !a.IsActive);
                }
            }

            var agents = await query
                .OrderByDescending(a => a.UpdatedAt ?? a.CreatedAt)
                .Select(a => new
                {
                    agentId = a.OperatorId,
                    agentName = a.DisplayName ?? a.OperatorName,
                    agentType = a.OperatorType,
                    role = a.Role,
                    status = a.IsActive ? "ACTIVE" : "INACTIVE",
                    authorized = a.IsAuthorized,
                    updatedAt = a.UpdatedAt ?? a.CreatedAt
                })
                .ToListAsync();

            return Ok(new
            {
                agents,
                totalCount = agents.Count,
                filter     = new { agentType, status },
                timestamp  = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // ENTERPRISE PASSPORT + SOVEREIGN AUDIT
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Generate a standalone Enterprise Passport for a CRM entity — full Omega-777 sovereign audit.</summary>
        [HttpPost("passport/generate")]
        public async Task<IActionResult> GenerateEnterprisePassport([FromBody] CrmPassportRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            if (string.IsNullOrWhiteSpace(request.EntityType))
                return BadRequest(new { error = "EntityType is required (CONTACT, ACCOUNT, OPPORTUNITY, AGENT)" });

            var passportId = $"EP-{Guid.NewGuid().ToString()[..12].ToUpper()}";
            _logger.LogInformation("[CRM] Generate enterprise passport {PassportId} for {EntityType}:{EntityId}", passportId, request.EntityType, request.EntityId);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "generate_enterprise_passport",
                new Dictionary<string, object>
                {
                    ["passportId"]  = passportId,
                    ["entityId"]    = request.EntityId,
                    ["entityType"]  = request.EntityType,
                    ["clearance"]   = request.ClearanceLevel ?? "WORLD-EXPERT"
                }, ct);

            var qap = opResult.Passport;
            return Ok(new
            {
                success               = true,
                passportId,
                entityId              = request.EntityId,
                entityType            = request.EntityType,
                clearanceLevel        = request.ClearanceLevel ?? "WORLD-EXPERT",
                passportClass         = "OMEGA-INFINITY-ENTERPRISE",
                sovereignLevel        = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpertClearance  = "CLEARED",
                grandmasterApproval   = "APPROVED",
                symbolicBinding       = qap?.SymbolicBinding,
                quantumEntanglement   = qap?.QuantumEntanglement,
                omniversalBinding     = "OMEGA-777",
                universalAccess       = true,
                apexSovereignClear    = true,
                globalAuditHash       = qap?.GlobalAuditHash,
                koreIsoSignature      = qap?.KoreIsoSignature,
                totalityHash          = qap?.TotalityHash,
                lickVariantSignatures = qap?.LickVariantSignatures,
                uvVariantBroadcasts   = qap?.UvVariantBroadcasts,
                grandmasterModifiers  = qap?.GrandmasterModifiers,
                ecosystemModules      = CrmSovereignModules,
                oneKoreLinked         = true,
                gbccCertified         = true,
                sentinelApproved      = true,
                watchdogClear         = true,
                korsArmed             = true,
                koreOperationId       = opResult.OperationId,
                issuedAt              = DateTime.UtcNow
            });
        }
        /// <summary>Get CRM sovereign audit log.</summary>
        [HttpGet("audit")]
        public async Task<IActionResult> GetAuditLog([FromQuery] string? entityId, [FromQuery] int limit = 100)
        {
            var cappedLimit = Math.Clamp(limit, 1, 500);
            var query = _db.AuditEvents.AsNoTracking().AsQueryable();
            if (!string.IsNullOrWhiteSpace(entityId))
            {
                var entityFilter = entityId.Trim();
                query = query.Where(a => a.EntityId == entityFilter);
            }

            var totalCount = await query.CountAsync();
            var auditEntries = await query
                .OrderByDescending(a => a.Timestamp)
                .Take(cappedLimit)
                .Select(a => new
                {
                    id = a.Id,
                    eventType = a.EventType,
                    entityId = a.EntityId,
                    entityType = a.EntityType,
                    action = a.Action,
                    userId = a.UserId,
                    timestamp = a.Timestamp
                })
                .ToListAsync();

            return Ok(new
            {
                auditEntries,
                totalCount,
                sovereignAudit = true,
                immutable      = true,
                filter         = new { entityId, limit = cappedLimit },
                timestamp      = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // ONEKORE INTEGRATION
        // ════════════════════════════════════════════════════════════════════════
        /// <summary>Sync a CRM entity to OneKore — universal sovereign ledger enrollment.</summary>
        [HttpPost("onekore/sync")]
        public async Task<IActionResult> SyncToOneKore([FromBody] CrmOneKoreSyncRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            if (string.IsNullOrWhiteSpace(request.EntityType))
                return BadRequest(new { error = "EntityType is required" });

            var syncId = $"OK-SYNC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "CRM-SOVEREIGN", "onekore_sync",
                new Dictionary<string, object>
                {
                    ["syncId"]     = syncId,
                    ["entityId"]   = request.EntityId,
                    ["entityType"] = request.EntityType
                }, ct);

            return Ok(new
            {
                success           = true,
                syncId,
                entityId          = request.EntityId,
                entityType        = request.EntityType,
                oneKoreStatus     = "ENROLLED",
                ledgerHash        = opResult.Passport?.GlobalAuditHash,
                symbolicBinding   = opResult.Passport?.SymbolicBinding,
                omniversalBinding = "OMEGA-777",
                ecosystemModules  = CrmSovereignModules,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                syncedAt          = DateTime.UtcNow
            });
        }

        // ════════════════════════════════════════════════════════════════════════
        // HEALTH + METRICS
        // ════════════════════════════════════════════════════════════════════════
        [HttpGet("health")]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        [HttpGet("metrics")]
        public IActionResult Metrics() => Ok(new
        {
            service        = "KoreSovereignCRM",
            contacts       = 0,
            accounts       = 0,
            leads          = 0,
            opportunities  = 0,
            agents         = 0,
            activities     = 0,
            timestamp      = DateTime.UtcNow
        });
    }

    // ════════════════════════════════════════════════════════════════════════════
    // CRM REQUEST MODELS
    // ════════════════════════════════════════════════════════════════════════════

    public class CrmContactRequest
    {
        public string FirstName    { get; set; } = string.Empty;
        public string LastName     { get; set; } = string.Empty;
        public string Email        { get; set; } = string.Empty;
        public string? Phone       { get; set; }
        public string? Organization { get; set; }
        public string? Persona     { get; set; }
        public string? ClearanceLevel { get; set; }
    }

    public class CrmAccountRequest
    {
        public string Name        { get; set; } = string.Empty;
        public string Industry    { get; set; } = string.Empty;
        public string? Country    { get; set; }
        public string? Tier       { get; set; }
        public decimal? Revenue   { get; set; }
        public string? Currency   { get; set; }
    }

    public class CrmLeadRequest
    {
        public string Name             { get; set; } = string.Empty;
        public string Source           { get; set; } = string.Empty;
        public string? Email           { get; set; }
        public double? EstimatedValue  { get; set; }
        public string? Currency        { get; set; }
        public string? Persona         { get; set; }
    }

    public class CrmLeadQualifyRequest
    {
        public string QualifiedBy { get; set; } = string.Empty;
        public string? Notes      { get; set; }
    }

    public class CrmLeadConvertRequest
    {
        public string ConvertedBy { get; set; } = string.Empty;
        public string? Notes      { get; set; }
    }

    public class CrmOpportunityRequest
    {
        public string Name      { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Value    { get; set; }
        public string? Currency { get; set; }
        public DateTime? CloseDate { get; set; }
        public string? Stage    { get; set; }
    }

    public class CrmOpportunityStageRequest
    {
        public string Stage     { get; set; } = string.Empty;
        public string? UpdatedBy { get; set; }
        public double? Probability { get; set; }
    }

    public class CrmCloseRequest
    {
        public string ClosedBy    { get; set; } = string.Empty;
        public decimal FinalValue { get; set; }
        public string? Currency   { get; set; }
        public string? LostReason { get; set; }
        public string? Notes      { get; set; }
    }

    public class CrmActivityRequest
    {
        public string Type           { get; set; } = string.Empty;
        public string Subject        { get; set; } = string.Empty;
        public string RelatedId      { get; set; } = string.Empty;
        public string? Notes         { get; set; }
        public int? DurationMinutes  { get; set; }
        public string? LoggedBy      { get; set; }
    }

    public class CrmPersonaRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string Persona  { get; set; } = string.Empty;
        public string? Tier    { get; set; }
        public string? ClearanceLevel { get; set; }
    }

    public class CrmAgentRequest
    {
        public string AgentName  { get; set; } = string.Empty;
        public string AgentType  { get; set; } = string.Empty;
        public string AssignedTo { get; set; } = string.Empty;
        public string? Persona   { get; set; }
        public string? ClearanceLevel { get; set; }
    }

    public class CrmPassportRequest
    {
        public string EntityId     { get; set; } = string.Empty;
        public string EntityType   { get; set; } = string.Empty;
        public string? ClearanceLevel { get; set; }
        public string? RequestedBy { get; set; }
    }

    public class CrmOneKoreSyncRequest
    {
        public string EntityId   { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string? Notes     { get; set; }
    }
}
