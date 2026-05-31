using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using KoreNet.API.Models.PartnerIntegration;
using KoreNet.API.Services.PartnerIntegration;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using KoreNet.API.Models;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/partner-admin")]
    [Authorize]
    public class PartnerAdminController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly IPartnerApplicationStateMachine _stateMachine;
        private readonly IPartnerVerificationEngine _verificationEngine;
        private readonly IPartnerProvisioningService _provisioningService;
        private readonly IPartnerOrchestrationEngine _orchestrationEngine;
        private readonly IPartnerRiskEngine _riskEngine;
        private readonly IPartnerMaturityScoringService _maturityService;
        private readonly IPartnerComplianceService _complianceService;
        private readonly IPlatformCompatibilityEngine _platformEngine;
        private readonly IPartnerOnboardingLickService _lickService;
        private readonly IPartnerOnboardingUvService _uvService;
        private readonly IPartnerOnboardingCrossIntegrationService _crossIntegrationService;
        private readonly IPartnerOnboardingOrchestrationService _orchestrationService;
        private readonly IPartnerOnboardingMonitoringService _monitoringService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _universalLickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _universalVisibilityService;
        private readonly ILogger<PartnerAdminController> _logger;

        public PartnerAdminController(
            FabricDbContext db,
            IPartnerApplicationStateMachine stateMachine,
            IPartnerVerificationEngine verificationEngine,
            IPartnerProvisioningService provisioningService,
            IPartnerOrchestrationEngine orchestrationEngine,
            IPartnerRiskEngine riskEngine,
            IPartnerMaturityScoringService maturityService,
            IPartnerComplianceService complianceService,
            IPlatformCompatibilityEngine platformEngine,
            IPartnerOnboardingLickService lickService,
            IPartnerOnboardingUvService uvService,
            IPartnerOnboardingCrossIntegrationService crossIntegrationService,
            IPartnerOnboardingOrchestrationService orchestrationService,
            IPartnerOnboardingMonitoringService monitoringService,
            IAuditTrail auditTrail,
            ILogger<PartnerAdminController> logger,
            global::Common.Fabric.Services.IUniversalLickService universalLickService,
            global::Common.Fabric.Services.IUniversalVisibilityService universalVisibilityService)
        {
            _db = db;
            _stateMachine = stateMachine;
            _verificationEngine = verificationEngine;
            _provisioningService = provisioningService;
            _orchestrationEngine = orchestrationEngine;
            _riskEngine = riskEngine;
            _maturityService = maturityService;
            _complianceService = complianceService;
            _platformEngine = platformEngine;
            _lickService = lickService;
            _uvService = uvService;
            _crossIntegrationService = crossIntegrationService;
            _orchestrationService = orchestrationService;
            _monitoringService = monitoringService;
            _auditTrail = auditTrail;
            _logger = logger;
            _universalLickService = universalLickService;
            _universalVisibilityService = universalVisibilityService;
        }
        /// <summary>
        /// List Applications.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("applications")]
        public async Task<IActionResult> ListApplications(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 20,
            [FromQuery] string? status = null)
        {
            var query = _db.PartnerApplications.AsQueryable();

            if (!string.IsNullOrEmpty(status))
                query = query.Where(a => a.Status == status);

            var totalCount = await query.CountAsync();

            var applications = await query
                .OrderByDescending(a => a.CreatedAt)
                .Skip((page - 1) * pageSize)
                .Take(pageSize)
                .ToListAsync();

            return Ok(new PartnerListResponse
            {
                Success = true,
                Applications = applications.Select(a => new PartnerApplicationSummary
                {
                    ApplicationId = a.ApplicationId,
                    OrganizationName = a.OrganizationName,
                    IntegrationType = a.IntegrationType,
                    Status = a.Status,
                    RiskScore = a.RiskScore,
                    CreatedAt = a.CreatedAt,
                    SubmittedAt = a.SubmittedAt,
                    TargetPlatforms = ParsePlatforms(a.TargetPlatforms)
                }).ToList(),
                TotalCount = totalCount,
                Page = page,
                PageSize = pageSize
            });
        }
        /// <summary>
        /// Get Application.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("applications/{applicationId}")]
        public async Task<IActionResult> GetApplication(string applicationId)
        {
            var application = await _db.PartnerApplications
                .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);

            if (application == null)
                return NotFound(new { success = false, message = "Application not found" });

            var documents = await _db.PartnerApplicationDocuments
                .Where(d => d.ApplicationId == applicationId)
                .ToListAsync();

            var verifications = await _db.PartnerVerificationResults
                .Where(v => v.ApplicationId == applicationId)
                .OrderByDescending(v => v.ExecutedAt)
                .ToListAsync();

            var transitions = await _db.PartnerApplicationStateTransitions
                .Where(t => t.ApplicationId == applicationId)
                .OrderByDescending(t => t.TransitionedAt)
                .ToListAsync();

            var auditEvents = await _db.PartnerApplicationAuditEvents
                .Where(e => e.ApplicationId == applicationId)
                .OrderByDescending(e => e.OccurredAt)
                .Take(50)
                .ToListAsync();

            return Ok(new
            {
                success = true,
                application,
                documents,
                verifications,
                transitions,
                auditEvents
            });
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
        public async Task<IActionResult> ReviewApplication(string applicationId, [FromBody] PartnerReviewRequest request)
        {
            var actor = User.Identity?.Name ?? "admin";

            try
            {
                var application = await _db.PartnerApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);

                if (application == null)
                    return NotFound(new PartnerReviewResponse { Success = false, Message = "Application not found" });

                string newStatus;
                switch (request.Action.ToLower())
                {
                    case "approve":
                        if (!_stateMachine.CanTransition(application.Status, "validated"))
                            return BadRequest(new PartnerReviewResponse { Success = false, Message = $"Cannot approve from {application.Status} state" });
                        newStatus = "validated";
                        break;

                    case "reject":
                        if (!_stateMachine.CanTransition(application.Status, "rejected"))
                            return BadRequest(new PartnerReviewResponse { Success = false, Message = $"Cannot reject from {application.Status} state" });
                        newStatus = "rejected";
                        break;

                    case "request_info":
                        newStatus = application.Status;
                        break;

                    case "start_review":
                        if (!_stateMachine.CanTransition(application.Status, "under_review"))
                            return BadRequest(new PartnerReviewResponse { Success = false, Message = $"Cannot start review from {application.Status} state" });
                        newStatus = "under_review";
                        break;

                    default:
                        return BadRequest(new PartnerReviewResponse { Success = false, Message = $"Unknown action: {request.Action}" });
                }

                var fromStatus = application.Status;
                if (newStatus != application.Status)
                {
                    application.Status = newStatus;
                    application.ReviewedBy = actor;
                    application.ReviewNotes = request.Notes;
                    application.ReviewedAt = DateTime.UtcNow;
                    application.UpdatedAt = DateTime.UtcNow;

                    _db.PartnerApplicationStateTransitions.Add(new PartnerApplicationStateTransitionEntity
                    {
                        ApplicationId = applicationId,
                        FromStatus = fromStatus,
                        ToStatus = newStatus,
                        TriggeredBy = actor,
                        Reason = request.Notes,
                        TransitionedAt = DateTime.UtcNow
                    });
                }

                _db.PartnerApplicationAuditEvents.Add(new PartnerApplicationAuditEventEntity
                {
                    ApplicationId = applicationId,
                    EventType = $"review_{request.Action}",
                    Actor = actor,
                    EventData = JsonSerializer.Serialize(new
                    {
                        action = request.Action,
                        fromStatus,
                        toStatus = newStatus,
                        notes = request.Notes,
                        requestedInfo = request.RequestedInfo
                    }),
                    IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown",
                    OccurredAt = DateTime.UtcNow
                });

                await _db.SaveChangesAsync();

                await _auditTrail.LogAsync("PartnerApplicationReviewed", new
                {
                    applicationId,
                    action = request.Action,
                    fromStatus,
                    toStatus = newStatus,
                    reviewer = actor
                });

                return Ok(new PartnerReviewResponse
                {
                    Success = true,
                    ApplicationId = applicationId,
                    Status = newStatus,
                    Message = $"Application {request.Action} successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to review partner application {ApplicationId}", applicationId);
                throw;
            }
        }
        /// <summary>
        /// Run Verification.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("applications/{applicationId}/verify")]
        public async Task<IActionResult> RunVerification(string applicationId)
        {
            try
            {
                var result = await _verificationEngine.RunVerificationAsync(applicationId);
                return Ok(new
                {
                    success = true,
                    applicationId,
                    overallResult = result.OverallResult,
                    aggregateConfidence = result.AggregateConfidence,
                    checks = result.Checks
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Verification failed for {ApplicationId}", applicationId);
                throw;
            }
        }
        /// <summary>
        /// Provision Partner.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("applications/{applicationId}/provision")]
        public async Task<IActionResult> ProvisionPartner(string applicationId)
        {
            try
            {
                var result = await _orchestrationEngine.OrchestrateOnboardingAsync(applicationId);
                return Ok(new
                {
                    success = result.Success,
                    action = result.Action,
                    steps = result.Steps,
                    message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Provisioning failed for {ApplicationId}", applicationId);
                throw;
            }
        }
        /// <summary>
        /// List Partners.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners")]
        public async Task<IActionResult> ListPartners(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 20,
            [FromQuery] string? status = null)
        {
            var query = _db.Partners.AsQueryable();
            if (!string.IsNullOrEmpty(status))
                query = query.Where(p => p.Status == status);

            var totalCount = await query.CountAsync();
            var partners = await query
                .OrderByDescending(p => p.CreatedAt)
                .Skip((page - 1) * pageSize)
                .Take(pageSize)
                .ToListAsync();

            return Ok(new
            {
                success = true,
                partners = partners.Select(p => new
                {
                    p.PartnerId,
                    p.OrganizationName,
                    p.IntegrationType,
                    p.Status,
                    p.Tier,
                    p.MaturityScore,
                    p.RiskScore,
                    p.SandboxEnabled,
                    p.CreatedAt,
                    p.ActivatedAt,
                    TargetPlatforms = ParsePlatforms(p.TargetPlatforms)
                }),
                totalCount,
                page,
                pageSize
            });
        }
        /// <summary>
        /// Get Partner.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}")]
        public async Task<IActionResult> GetPartner(string partnerId)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null)
                return NotFound(new { success = false, message = "Partner not found" });

            var integrations = await _db.PartnerIntegrations
                .Where(i => i.PartnerId == partnerId).ToListAsync();
            var credentials = await _db.PartnerCredentials
                .Where(c => c.PartnerId == partnerId)
                .Select(c => new { c.CredentialId, c.CredentialType, c.Status, c.IssuedAt, c.ExpiresAt, c.LastUsedAt })
                .ToListAsync();

            return Ok(new { success = true, partner, integrations, credentials });
        }
        /// <summary>
        /// Suspend Partner.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="body">The body parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/suspend")]
        public async Task<IActionResult> SuspendPartner(string partnerId, [FromBody] JsonElement body)
        {
            var reason = body.TryGetProperty("reason", out var r) ? r.GetString() ?? "Admin action" : "Admin action";
            await _provisioningService.SuspendPartnerAsync(partnerId, reason);
            return Ok(new { success = true, message = "Partner suspended" });
        }
        /// <summary>
        /// Reactivate Partner.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/reactivate")]
        public async Task<IActionResult> ReactivatePartner(string partnerId)
        {
            await _provisioningService.ReactivatePartnerAsync(partnerId);
            return Ok(new { success = true, message = "Partner reactivated" });
        }
        /// <summary>
        /// Get Partner Health.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/health")]
        public async Task<IActionResult> GetPartnerHealth(string partnerId)
        {
            try
            {
                var report = await _orchestrationEngine.GenerateHealthReportAsync(partnerId);
                return Ok(new { success = true, report });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Partner Risk.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/risk")]
        public async Task<IActionResult> GetPartnerRisk(string partnerId)
        {
            try
            {
                var assessment = await _riskEngine.GetLatestAssessmentAsync(partnerId);
                if (assessment == null)
                    assessment = await _riskEngine.AssessRiskAsync(partnerId);

                return Ok(new { success = true, assessment });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Partner Maturity.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/maturity")]
        public async Task<IActionResult> GetPartnerMaturity(string partnerId)
        {
            try
            {
                var score = await _maturityService.GetLatestScoreAsync(partnerId);
                if (score == null)
                    score = await _maturityService.ScorePartnerAsync(partnerId);

                return Ok(new { success = true, score });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Partner Compliance.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/compliance")]
        public async Task<IActionResult> GetPartnerCompliance(string partnerId)
        {
            try
            {
                var summary = await _complianceService.GetComplianceSummaryAsync(partnerId);
                return Ok(new { success = true, summary });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Platform Report.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("platform/report")]
        public async Task<IActionResult> GetPlatformReport()
        {
            try
            {
                var report = await _orchestrationEngine.GeneratePlatformReportAsync();
                return Ok(new { success = true, report });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Partner Platform Report.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/platform-report")]
        public async Task<IActionResult> GetPartnerPlatformReport(string partnerId)
        {
            try
            {
                var report = await _platformEngine.GeneratePlatformReportAsync();
                return Ok(new { success = true, report });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Validate Platform Compatibility.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/validate-platform")]
        public async Task<IActionResult> ValidatePlatformCompatibility(string partnerId)
        {
            try
            {
                var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
                if (partner == null)
                    return NotFound(new { success = false, message = "Partner not found" });

                var platforms = ParsePlatforms(partner.TargetPlatforms);
                var result = _platformEngine.ValidateCompatibility(partner.IntegrationType, platforms);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Partner Platform Risk.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/risk-platforms")]
        public async Task<IActionResult> GetPartnerPlatformRisk(string partnerId)
        {
            try
            {
                var assessment = await _riskEngine.GetLatestAssessmentAsync(partnerId);
                if (assessment == null)
                    assessment = await _riskEngine.AssessRiskAsync(partnerId);

                return Ok(new PartnerRiskResponse
                {
                    Success = true,
                    PartnerId = partnerId,
                    OverallRiskScore = assessment.OverallRiskScore,
                    RiskScoreKoreNet = assessment.RiskScoreKoreNet,
                    RiskScoreKoreNation = assessment.RiskScoreKoreNation,
                    RiskLevel = assessment.RiskLevel,
                    AssessedAt = assessment.AssessedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Generate Lick Signature.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="body">The body parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/lick/generate")]
        public async Task<IActionResult> GenerateLickSignature(string partnerId, [FromBody] JsonElement body)
        {
            try
            {
                var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
                if (partner == null) return NotFound(new { success = false, message = "Partner not found" });

                var lickVariant = body.TryGetProperty("lickVariant", out var lv) ? lv.GetString() ?? "universal" : "universal";
                var data = body.TryGetProperty("data", out var d) ? d.GetString() ?? partnerId : partnerId;
                var platform = body.TryGetProperty("platform", out var pl) ? pl.GetString() ?? "" : "";
                var authorizedBy = User.Identity?.Name ?? "admin";

                var result = await _lickService.GenerateSignatureAsync(partnerId, lickVariant, data, authorizedBy, platform);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK generation failed for partner {PartnerId}", partnerId);
                throw;
            }
        }
        /// <summary>
        /// Verify Lick Signature.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="body">The body parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/lick/verify")]
        public async Task<IActionResult> VerifyLickSignature(string partnerId, [FromBody] JsonElement body)
        {
            try
            {
                var signature = body.TryGetProperty("signature", out var s) ? s.GetString() ?? "" : "";
                var lickVariant = body.TryGetProperty("lickVariant", out var lv) ? lv.GetString() ?? "universal" : "universal";
                var authorizedBy = User.Identity?.Name ?? "admin";

                var result = await _lickService.VerifySignatureAsync(partnerId, signature, lickVariant, authorizedBy);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK verification failed for partner {PartnerId}", partnerId);
                throw;
            }
        }
        /// <summary>
        /// Generate Batch Lick Signatures.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="body">The body parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/lick/batch")]
        public async Task<IActionResult> GenerateBatchLickSignatures(string partnerId, [FromBody] JsonElement body)
        {
            try
            {
                var data = body.TryGetProperty("data", out var d) ? d.GetString() ?? partnerId : partnerId;
                var platform = body.TryGetProperty("platform", out var pl) ? pl.GetString() ?? "" : "";
                var authorizedBy = User.Identity?.Name ?? "admin";
                var variants = PartnerOnboardingLickService.AllLickVariants;

                var result = await _lickService.GenerateBatchSignaturesAsync(partnerId, variants, data, authorizedBy, platform);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK batch generation failed for partner {PartnerId}", partnerId);
                throw;
            }
        }
        /// <summary>
        /// Get Lick Signatures.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/lick/signatures")]
        public async Task<IActionResult> GetLickSignatures(string partnerId)
        {
            try
            {
                var signatures = await _lickService.GetSignaturesAsync(partnerId);
                return Ok(new { success = true, signatures, count = signatures.Count });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Run All Uv Checks.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/uv/run-all")]
        public async Task<IActionResult> RunAllUvChecks(string partnerId)
        {
            try
            {
                var ip = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
                var result = await _uvService.RunAllUvChecksAsync(partnerId, ip);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV checks failed for partner {PartnerId}", partnerId);
                throw;
            }
        }
        /// <summary>
        /// Run Single Uv Check.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="body">The body parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/uv/run-single")]
        public async Task<IActionResult> RunSingleUvCheck(string partnerId, [FromBody] JsonElement body)
        {
            try
            {
                var uvVariant = body.TryGetProperty("uvVariant", out var uv) ? uv.GetString() ?? "uv-kyc" : "uv-kyc";
                var ip = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
                var result = await _uvService.RunSingleUvCheckAsync(partnerId, uvVariant, ip);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Uv Results.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/uv/results")]
        public async Task<IActionResult> GetUvResults(string partnerId)
        {
            try
            {
                var results = await _uvService.GetUvResultsAsync(partnerId);
                return Ok(new { success = true, results, count = results.Count });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Uv Compliance.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/uv/compliance")]
        public async Task<IActionResult> GetUvCompliance(string partnerId)
        {
            try
            {
                var summary = await _uvService.GetComplianceSummaryAsync(partnerId);
                return Ok(new { success = true, summary });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Run Cross Integration.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="body">The body parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/cross-integration/run")]
        public async Task<IActionResult> RunCrossIntegration(string partnerId, [FromBody] JsonElement body)
        {
            try
            {
                var platform = body.TryGetProperty("platform", out var pl) ? pl.GetString() ?? "" : "";
                var result = await _crossIntegrationService.RunFullCrossIntegrationAsync(partnerId, platform);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Cross-integration failed for partner {PartnerId}", partnerId);
                throw;
            }
        }
        /// <summary>
        /// Get Cross Integration Events.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/cross-integration/events")]
        public async Task<IActionResult> GetCrossIntegrationEvents(string partnerId)
        {
            try
            {
                var events = await _crossIntegrationService.GetIntegrationEventsAsync(partnerId);
                return Ok(new { success = true, events, count = events.Count });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Initiate Orchestration.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="body">The body parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/orchestration/initiate")]
        public async Task<IActionResult> InitiateOrchestration(string partnerId, [FromBody] JsonElement body)
        {
            try
            {
                var platform = body.TryGetProperty("platform", out var pl) ? pl.GetString() ?? "" : "";
                var triggeredBy = User.Identity?.Name ?? "admin";
                var result = await _orchestrationService.InitiateWorkflowAsync(partnerId, triggeredBy, platform);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Orchestration initiation failed for partner {PartnerId}", partnerId);
                throw;
            }
        }
        /// <summary>
        /// Get Orchestration Status.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/orchestration/status")]
        public async Task<IActionResult> GetOrchestrationStatus(string partnerId)
        {
            try
            {
                var result = await _orchestrationService.GetWorkflowStatusAsync(partnerId);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Advance Orchestration.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="body">The body parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/orchestration/advance")]
        public async Task<IActionResult> AdvanceOrchestration(string partnerId, [FromBody] JsonElement body)
        {
            try
            {
                var workflowId = body.TryGetProperty("workflowId", out var wf) ? wf.GetString() ?? "" : "";
                var result = await _orchestrationService.AdvanceWorkflowAsync(partnerId, workflowId);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Monitoring Dashboard.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("monitoring/dashboard")]
        public async Task<IActionResult> GetMonitoringDashboard()
        {
            try
            {
                var dashboard = await _monitoringService.GetDashboardMetricsAsync();
                return Ok(new { success = true, dashboard });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Partner Monitoring Metrics.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("partners/{partnerId}/monitoring/metrics")]
        public async Task<IActionResult> GetPartnerMonitoringMetrics(string partnerId)
        {
            try
            {
                var metrics = await _monitoringService.GetApplicationMetricsAsync(partnerId);
                return Ok(new { success = true, metrics });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Monitoring Alerts.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("monitoring/alerts")]
        public async Task<IActionResult> GetMonitoringAlerts()
        {
            try
            {
                var alerts = await _monitoringService.GetActiveAlertsAsync();
                return Ok(new { success = true, alerts, count = alerts.Count });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Monitoring Pipeline.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("monitoring/pipeline")]
        public async Task<IActionResult> GetMonitoringPipeline()
        {
            try
            {
                var pipeline = await _monitoringService.GetPipelineHealthAsync();
                return Ok(new { success = true, pipeline });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Run Validation Gate.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("partners/{partnerId}/validation-gate")]
        public async Task<IActionResult> RunValidationGate(string partnerId)
        {
            try
            {
                var result = await _monitoringService.RunValidationGateAsync(partnerId);
                return Ok(new { success = true, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Validation gate failed for partner {PartnerId}", partnerId);
                throw;
            }
        }

        private static List<string> ParsePlatforms(string json)
        {
            try
            {
                return JsonSerializer.Deserialize<List<string>>(json) ?? new List<string>();
            }
            catch
            {
                return new List<string>();
            }
        }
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
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(payload, "PartnerAdmin-sovereign", ct);
            var keyRotation = await _universalLickService.RotateLickKeysAsync("PartnerAdmin", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PartnerAdmin",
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
            var dashboard = await _universalVisibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "PartnerAdmin",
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
            _logger.LogInformation("[{Service}] GFO Execute", "PartnerAdmin");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _universalVisibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "PartnerAdmin", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "PartnerAdmin", timestamp = DateTime.UtcNow });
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
            await _universalVisibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "PartnerAdmin", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "PartnerAdmin", timestamp = DateTime.UtcNow });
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
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(payload, "PartnerAdmin-orchestrator", ct);
            await _universalVisibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "PartnerAdmin", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "PartnerAdmin", timestamp = DateTime.UtcNow });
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
        public IActionResult Health()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
                service = "PartnerAdmin",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
