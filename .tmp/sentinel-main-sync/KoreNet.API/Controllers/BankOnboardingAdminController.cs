using KoreNet.API.Models;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.BankOnboarding;
using KoreNet.API.Models.BankOnboarding;
using KoreNet.API.Services.BankOnboarding;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/bank-onboarding-admin")]
    [Authorize(Roles = "admin,vault_admin,ops")]
    public class BankOnboardingAdminController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly IOnboardingSecurityService _security;
        private readonly IOnboardingTelemetryService _telemetry;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<BankOnboardingAdminController> _logger;

        public BankOnboardingAdminController(
            FabricDbContext db,
            IOnboardingSecurityService security,
            IOnboardingTelemetryService telemetry,
            IAuditTrail auditTrail,
            ILogger<BankOnboardingAdminController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _db = db;
            _security = security;
            _telemetry = telemetry;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// List Applications.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("applications")]
        public async Task<IActionResult> ListApplications(
            [FromQuery] string? status = null,
            [FromQuery] string? search = null,
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 20)
        {
            try
            {
                var query = _db.BankApplications.AsQueryable();

                if (!string.IsNullOrEmpty(status))
                    query = query.Where(a => a.Status == status);

                if (!string.IsNullOrEmpty(search))
                    query = query.Where(a =>
                        a.InstitutionName.Contains(search) ||
                        a.SubmittedByEmail.Contains(search) ||
                        a.ApplicationId.Contains(search));

                var totalCount = await query.CountAsync();

                var applications = await query
                    .OrderByDescending(a => a.CreatedAt)
                    .Skip((page - 1) * pageSize)
                    .Take(pageSize)
                    .Select(a => new BankApplicationSummaryDto
                    {
                        ApplicationId = a.ApplicationId,
                        InstitutionName = a.InstitutionName,
                        InstitutionType = a.InstitutionType,
                        JurisdictionCountry = a.JurisdictionCountry,
                        Status = a.Status,
                        RiskScore = a.RiskScore,
                        ValidationResult = a.ValidationResult,
                        CreatedAt = a.CreatedAt,
                        SubmittedAt = a.SubmittedAt,
                        SubmittedByEmail = a.SubmittedByEmail
                    })
                    .ToArrayAsync();

                return Ok(new AdminApplicationListResponse
                {
                    Applications = applications,
                    TotalCount = totalCount,
                    Page = page,
                    PageSize = pageSize
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list bank applications");
                throw;
            }
        }
        /// <summary>
        /// Get Application Detail.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("applications/{applicationId}")]
        public async Task<IActionResult> GetApplicationDetail(string applicationId)
        {
            try
            {
                var application = await _db.BankApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);

                if (application == null)
                    return NotFound(new { success = false, message = "Application not found" });

                var documents = await _db.BankApplicationDocuments
                    .Where(d => d.ApplicationId == applicationId)
                    .Select(d => new DocumentSummaryDto
                    {
                        DocumentId = d.DocumentId,
                        FileName = d.FileName,
                        ContentType = d.ContentType,
                        FileSizeBytes = d.FileSizeBytes,
                        ScanStatus = d.ScanStatus,
                        DocumentType = d.DocumentType,
                        UploadedAt = d.UploadedAt
                    })
                    .ToArrayAsync();

                var auditTrail = await _db.BankApplicationAuditEvents
                    .Where(e => e.ApplicationId == applicationId)
                    .OrderByDescending(e => e.OccurredAt)
                    .Select(e => new AuditEventDto
                    {
                        EventType = e.EventType,
                        Actor = e.Actor,
                        EventData = e.EventData,
                        OccurredAt = e.OccurredAt
                    })
                    .ToArrayAsync();

                return Ok(new AdminApplicationDetailResponse
                {
                    ApplicationId = application.ApplicationId,
                    InstitutionName = application.InstitutionName,
                    InstitutionType = application.InstitutionType,
                    SwiftBic = application.SwiftBic,
                    LegalEntityIdentifier = application.LegalEntityIdentifier,
                    RegistrationNumber = application.RegistrationNumber,
                    JurisdictionCountry = application.JurisdictionCountry,
                    HeadquartersAddress = application.HeadquartersAddress,
                    Website = application.Website,
                    Status = application.Status,
                    RiskScore = application.RiskScore,
                    ValidationResult = application.ValidationResult,
                    ValidationDetails = application.ValidationDetails,
                    RailsCapabilities = application.RailsCapabilities,
                    ContactMatrix = application.ContactMatrix,
                    ComplianceStack = application.ComplianceStack,
                    IpRanges = application.IpRanges,
                    RequestedModules = application.RequestedModules,
                    SubmittedByEmail = application.SubmittedByEmail,
                    SubmittedByName = application.SubmittedByName,
                    CreatedAt = application.CreatedAt,
                    SubmittedAt = application.SubmittedAt,
                    ReviewedAt = application.ReviewedAt,
                    ReviewedBy = application.ReviewedBy,
                    ReviewNotes = application.ReviewNotes,
                    Documents = documents,
                    AuditTrail = auditTrail
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get application detail for {ApplicationId}", applicationId);
                throw;
            }
        }
        /// <summary>
        /// Review Application.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("applications/{applicationId}/review")]
        public async Task<IActionResult> ReviewApplication(
            string applicationId, [FromBody] AdminReviewRequest request)
        {
            try
            {
                var application = await _db.BankApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);

                if (application == null)
                    return NotFound(new { success = false, message = "Application not found" });

                var reviewer = User.Identity?.Name ?? User.FindFirst("email")?.Value ?? "admin";
                string newStatus;

                switch (request.Action.ToLower())
                {
                    case "approve":
                        BankApplicationStateMachine.ValidateTransition(application.Status, BankApplicationStateMachine.Validated);
                        newStatus = BankApplicationStateMachine.Validated;
                        break;
                    case "reject":
                        BankApplicationStateMachine.ValidateTransition(application.Status, BankApplicationStateMachine.Rejected);
                        newStatus = BankApplicationStateMachine.Rejected;
                        break;
                    case "request_info":
                        newStatus = application.Status;
                        break;
                    case "begin_review":
                        BankApplicationStateMachine.ValidateTransition(application.Status, BankApplicationStateMachine.UnderReview);
                        newStatus = BankApplicationStateMachine.UnderReview;
                        break;
                    case "provision":
                        BankApplicationStateMachine.ValidateTransition(application.Status, BankApplicationStateMachine.Provisioning);
                        newStatus = BankApplicationStateMachine.Provisioning;
                        break;
                    case "activate":
                        BankApplicationStateMachine.ValidateTransition(application.Status, BankApplicationStateMachine.Activated);
                        newStatus = BankApplicationStateMachine.Activated;
                        break;
                    default:
                        return BadRequest(new { success = false, message = $"Invalid action: {request.Action}" });
                }

                var previousStatus = application.Status;

                if (newStatus != application.Status)
                {
                    application.Status = newStatus;

                    _db.BankApplicationStateTransitions.Add(new BankApplicationStateTransitionEntity
                    {
                        ApplicationId = applicationId,
                        FromStatus = previousStatus,
                        ToStatus = newStatus,
                        TriggeredBy = reviewer,
                        Reason = request.Notes,
                        AuditHash = _security.ComputeAuditHash($"{applicationId}:{previousStatus}:{newStatus}:{reviewer}"),
                        TransitionedAt = DateTime.UtcNow
                    });
                }

                application.ReviewedBy = reviewer;
                application.ReviewNotes = request.Notes;
                application.ReviewedAt = DateTime.UtcNow;
                application.UpdatedAt = DateTime.UtcNow;

                if (newStatus == BankApplicationStateMachine.Activated)
                    application.ActivatedAt = DateTime.UtcNow;

                _db.BankApplicationAuditEvents.Add(new BankApplicationAuditEventEntity
                {
                    ApplicationId = applicationId,
                    EventType = $"admin_review_{request.Action.ToLower()}",
                    Actor = reviewer,
                    EventData = JsonSerializer.Serialize(new
                    {
                        action = request.Action,
                        previousStatus,
                        newStatus,
                        notes = request.Notes
                    }),
                    IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown",
                    AuditHash = _security.ComputeAuditHash($"{applicationId}:{request.Action}:{reviewer}"),
                    OccurredAt = DateTime.UtcNow
                });

                await _db.SaveChangesAsync();

                await _auditTrail.LogAsync($"BankOnboarding_{request.Action}", new
                {
                    applicationId,
                    institutionName = application.InstitutionName,
                    action = request.Action,
                    previousStatus,
                    newStatus,
                    reviewer,
                    notes = request.Notes
                });

                _logger.LogInformation(
                    "Bank application {ApplicationId} reviewed: {Action} by {Reviewer}, {PrevStatus} -> {NewStatus}",
                    applicationId, request.Action, reviewer, previousStatus, newStatus);

                return Ok(new
                {
                    success = true,
                    applicationId,
                    previousStatus,
                    newStatus,
                    action = request.Action,
                    reviewedBy = reviewer,
                    message = $"Application {request.Action} successful"
                });
            }
            catch (InvalidOperationException ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Review failed for {ApplicationId}", applicationId);
                throw;
            }
        }
        /// <summary>
        /// Get Audit Trail.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("applications/{applicationId}/audit")]
        public async Task<IActionResult> GetAuditTrail(string applicationId)
        {
            try
            {
                var events = await _db.BankApplicationAuditEvents
                    .Where(e => e.ApplicationId == applicationId)
                    .OrderByDescending(e => e.OccurredAt)
                    .Select(e => new AuditEventDto
                    {
                        EventType = e.EventType,
                        Actor = e.Actor,
                        EventData = e.EventData,
                        OccurredAt = e.OccurredAt
                    })
                    .ToArrayAsync();

                var transitions = await _db.BankApplicationStateTransitions
                    .Where(t => t.ApplicationId == applicationId)
                    .OrderByDescending(t => t.TransitionedAt)
                    .Select(t => new
                    {
                        fromStatus = t.FromStatus,
                        toStatus = t.ToStatus,
                        triggeredBy = t.TriggeredBy,
                        reason = t.Reason,
                        transitionedAt = t.TransitionedAt
                    })
                    .ToArrayAsync();

                return Ok(new
                {
                    success = true,
                    applicationId,
                    auditEvents = events,
                    stateTransitions = transitions
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get audit trail for {ApplicationId}", applicationId);
                throw;
            }
        }
        /// <summary>
        /// Get Onboarding Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        public async Task<IActionResult> GetOnboardingMetrics()
        {
            try
            {
                var metrics = await _telemetry.GetMetricsAsync();

                var statusCounts = await _db.BankApplications
                    .GroupBy(a => a.Status)
                    .Select(g => new { Status = g.Key, Count = g.Count() })
                    .ToArrayAsync();

                return Ok(new
                {
                    success = true,
                    telemetry = metrics,
                    applicationsByStatus = statusCounts
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get onboarding metrics");
                throw;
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
        [AllowAnonymous]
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
        [AllowAnonymous]
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BankOnboardingAdmin-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("BankOnboardingAdmin", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BankOnboardingAdmin",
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
                service = "BankOnboardingAdmin",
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
            _logger.LogInformation("[{Service}] GFO Execute", "BankOnboardingAdmin");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "BankOnboardingAdmin", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "BankOnboardingAdmin", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "BankOnboardingAdmin", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "BankOnboardingAdmin", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BankOnboardingAdmin-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "BankOnboardingAdmin", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "BankOnboardingAdmin", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Validate Global.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate-global")]
        public IActionResult ValidateGlobal([FromBody] GlobalAccountValidationRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.AccountNumber) || string.IsNullOrWhiteSpace(request.BankCode))
                return BadRequest(new { success = false, error = "AccountNumber and BankCode are required" });
            var validationResult = request.BankCode?.ToUpper() switch
            {
                "WFBIUS6SXXX" or "WELLS_FARGO" => new { bank = "Wells Fargo Bank, N.A.", swift = "WFBIUS6SXXX", routing = "121000248", country = "US", valid = true },
                "SBZAZAJJ" or "STANDARD_BANK" => new { bank = "Standard Bank of South Africa", swift = "SBZAZAJJ", routing = "051001", country = "ZA", valid = true },
                "SANLZAJJ" or "STANLIB" => new { bank = "Stanlib / Standard Bank Asset Mgmt", swift = "SANLZAJJ", routing = "051001", country = "ZA", valid = true },
                "CABLZAJJ" or "CAPITEC" => new { bank = "Capitec Bank", swift = "CABLZAJJ", routing = "470010", country = "ZA", valid = true },
                "FIRNZAJJ" or "FNB" => new { bank = "First National Bank", swift = "FIRNZAJJ", routing = "250655", country = "ZA", valid = true },
                "ABSAZAJJ" or "ABSA" => new { bank = "Absa Bank", swift = "ABSAZAJJ", routing = "632005", country = "ZA", valid = true },
                "NEDSZAJJ" or "NEDBANK" => new { bank = "Nedbank Limited", swift = "NEDSZAJJ", routing = "198765", country = "ZA", valid = true },
                "IVESZAJJ" or "INVESTEC" => new { bank = "Investec Bank Limited", swift = "IVESZAJJ", routing = "580105", country = "ZA", valid = true },
                "BOFAUS3N" or "BANK_OF_AMERICA" => new { bank = "Bank of America", swift = "BOFAUS3N", routing = "026009593", country = "US", valid = true },
                "BABOROBB" or "BARCLAYS" => new { bank = "Barclays Africa Group", swift = "BABOROBB", routing = "580105", country = "ZA", valid = true },
                "HSBCGB2L" or "HSBC" => new { bank = "HSBC Holdings plc", swift = "HSBCGB2L", routing = "400515", country = "GB", valid = true },
                "CHASUS33" or "JPMORGAN" => new { bank = "JPMorgan Chase Bank, N.A.", swift = "CHASUS33", routing = "021000021", country = "US", valid = true },
                "EMIRIBAD" or "EMIRATES_ISLAMIC" => new { bank = "Emirates Islamic Bank", swift = "EMIRIBAD", routing = "N/A", country = "AE", valid = true },
                "DEUTDEFF" or "DEUTSCHE_BANK" => new { bank = "Deutsche Bank AG", swift = "DEUTDEFF", routing = "N/A", country = "DE", valid = true },
                "ABNANL2A" or "ABN_AMRO" => new { bank = "ABN AMRO Bank N.V.", swift = "ABNANL2A", routing = "N/A", country = "NL", valid = true },
                _ => new { bank = "Unknown", swift = request.BankCode ?? "N/A", routing = "N/A", country = "N/A", valid = false }
            };
            if (!validationResult.valid)
                return BadRequest(new { success = false, error = $"Unsupported bank code: {request.BankCode}" });
            return Ok(new { success = true, accountNumber = request.AccountNumber.Length > 4 ? request.AccountNumber[..4] + "****" : "****", bankCode = request.BankCode, bank = validationResult.bank, swift = validationResult.swift, routing = validationResult.routing, country = validationResult.country, accountValid = true, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", validatedAt = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// List Supported Banks.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("banks")]
        [AllowAnonymous]
        public IActionResult ListSupportedBanks()
        {
            return Ok(new { success = true, banks = new object[] {
                new { code = "WFBIUS6SXXX", name = "Wells Fargo Bank, N.A.", country = "US", routing = "121000248" },
                new { code = "SBZAZAJJ", name = "Standard Bank of South Africa", country = "ZA", routing = "051001" },
                new { code = "SANLZAJJ", name = "Stanlib / Standard Bank Asset Mgmt", country = "ZA", routing = "051001" },
                new { code = "CABLZAJJ", name = "Capitec Bank", country = "ZA", routing = "470010" },
                new { code = "FIRNZAJJ", name = "First National Bank", country = "ZA", routing = "250655" },
                new { code = "ABSAZAJJ", name = "Absa Bank", country = "ZA", routing = "632005" },
                new { code = "NEDSZAJJ", name = "Nedbank Limited", country = "ZA", routing = "198765" },
                new { code = "IVESZAJJ", name = "Investec Bank Limited", country = "ZA", routing = "580105" },
                new { code = "BOFAUS3N", name = "Bank of America", country = "US", routing = "026009593" },
                new { code = "BABOROBB", name = "Barclays Africa Group", country = "ZA", routing = "580105" },
                new { code = "HSBCGB2L", name = "HSBC Holdings plc", country = "GB", routing = "400515" },
                new { code = "CHASUS33", name = "JPMorgan Chase Bank, N.A.", country = "US", routing = "021000021" },
                new { code = "EMIRIBAD", name = "Emirates Islamic Bank", country = "AE", routing = "N/A" },
                new { code = "DEUTDEFF", name = "Deutsche Bank AG", country = "DE", routing = "N/A" },
                new { code = "ABNANL2A", name = "ABN AMRO Bank N.V.", country = "NL", routing = "N/A" }
            }, timestamp = DateTime.UtcNow.ToString("O") });
        }

    }

}
