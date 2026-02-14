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
        private readonly IAuditTrail _auditTrail;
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
            IAuditTrail auditTrail,
            ILogger<PartnerAdminController> logger)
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
            _auditTrail = auditTrail;
            _logger = logger;
        }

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
                return StatusCode(500, new PartnerReviewResponse { Success = false, Message = "Internal server error" });
            }
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }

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

        [HttpPost("partners/{partnerId}/suspend")]
        public async Task<IActionResult> SuspendPartner(string partnerId, [FromBody] JsonElement body)
        {
            var reason = body.TryGetProperty("reason", out var r) ? r.GetString() ?? "Admin action" : "Admin action";
            await _provisioningService.SuspendPartnerAsync(partnerId, reason);
            return Ok(new { success = true, message = "Partner suspended" });
        }

        [HttpPost("partners/{partnerId}/reactivate")]
        public async Task<IActionResult> ReactivatePartner(string partnerId)
        {
            await _provisioningService.ReactivatePartnerAsync(partnerId);
            return Ok(new { success = true, message = "Partner reactivated" });
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }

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
                return StatusCode(500, new { success = false, message = ex.Message });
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
    }
}
