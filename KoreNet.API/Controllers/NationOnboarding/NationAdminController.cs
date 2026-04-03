using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using KoreNet.API.Models.NationOnboarding;
using KoreNet.API.Services.NationOnboarding;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers.NationOnboarding
{
    [ApiController]
    [Route("api/nation/admin")]
    public class NationAdminController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly INationOnboardingTelemetryService _telemetry;
        private readonly INationOnboardingSecurityService _securityService;
        private readonly INationWorkflowOrchestrator _workflowOrchestrator;
        private readonly INationSovereignPolicyEngine _policyEngine;
        private readonly ILogger<NationAdminController> _logger;

        public NationAdminController(
            FabricDbContext db,
            INationOnboardingTelemetryService telemetry,
            INationOnboardingSecurityService securityService,
            INationWorkflowOrchestrator workflowOrchestrator,
            INationSovereignPolicyEngine policyEngine,
            ILogger<NationAdminController> logger)
        {
            _db = db;
            _telemetry = telemetry;
            _securityService = securityService;
            _workflowOrchestrator = workflowOrchestrator;
            _policyEngine = policyEngine;
            _logger = logger;
        }

        /// <summary>
        /// Get Country Queue.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("queue/country")]
        public async Task<IActionResult> GetCountryQueue([FromQuery] string? state = null, [FromQuery] int page = 1, [FromQuery] int pageSize = 20)
        {
            var query = _db.CountryApplications.AsQueryable();
            if (!string.IsNullOrEmpty(state))
                query = query.Where(a => a.State == state);

            var total = await query.CountAsync();
            var items = await query
                .OrderByDescending(a => a.CreatedAt)
                .Skip((page - 1) * pageSize)
                .Take(pageSize)
                .Select(a => new NationAdminQueueItem
                {
                    ApplicationId = a.ApplicationId,
                    LegalName = a.LegalName,
                    State = a.State,
                    RiskScore = a.RiskScore,
                    ValidationStatus = a.ValidationStatus,
                    ReviewerId = a.ReviewerId,
                    CreatedAt = a.CreatedAt,
                    UpdatedAt = a.UpdatedAt
                })
                .ToListAsync();

            return Ok(new NationAdminQueueResponse
            {
                QueueType = "country",
                TotalCount = total,
                PendingReview = await _db.CountryApplications.CountAsync(a => a.State == NationApplicationStates.Submitted || a.State == NationApplicationStates.UnderReview),
                HighRisk = await _db.CountryApplications.CountAsync(a => a.RiskScore >= 70),
                Items = items
            });
        }

        /// <summary>
        /// Get Kingdom Queue.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("queue/kingdom")]
        public async Task<IActionResult> GetKingdomQueue([FromQuery] string? state = null, [FromQuery] int page = 1, [FromQuery] int pageSize = 20)
        {
            var query = _db.KingdomApplications.AsQueryable();
            if (!string.IsNullOrEmpty(state))
                query = query.Where(a => a.State == state);

            var total = await query.CountAsync();
            var items = await query
                .OrderByDescending(a => a.CreatedAt)
                .Skip((page - 1) * pageSize)
                .Take(pageSize)
                .Select(a => new NationAdminQueueItem
                {
                    ApplicationId = a.ApplicationId,
                    LegalName = a.LegalName,
                    State = a.State,
                    RiskScore = a.RiskScore,
                    ValidationStatus = a.ValidationStatus,
                    ReviewerId = a.ReviewerId,
                    CreatedAt = a.CreatedAt,
                    UpdatedAt = a.UpdatedAt
                })
                .ToListAsync();

            return Ok(new NationAdminQueueResponse
            {
                QueueType = "kingdom",
                TotalCount = total,
                PendingReview = await _db.KingdomApplications.CountAsync(a => a.State == NationApplicationStates.Submitted || a.State == NationApplicationStates.UnderReview),
                HighRisk = await _db.KingdomApplications.CountAsync(a => a.RiskScore >= 70),
                Items = items
            });
        }

        /// <summary>
        /// Review Application.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("review")]
        public async Task<IActionResult> ReviewApplication([FromBody] NationAdminReviewRequest request)
        {
            if (!ModelState.IsValid)
                return BadRequest(new NationAdminReviewResponse { Success = false, Message = "Invalid request" });

            if (request.EntityType == "country")
                return await ReviewCountryApplication(request);
            else if (request.EntityType == "kingdom")
                return await ReviewKingdomApplication(request);

            return BadRequest(new NationAdminReviewResponse { Success = false, Message = "Invalid entity type" });
        }

        private async Task<IActionResult> ReviewCountryApplication(NationAdminReviewRequest request)
        {
            var app = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == request.ApplicationId);
            if (app == null)
                return NotFound(new NationAdminReviewResponse { Success = false, Message = "Application not found" });

            string newState;
            switch (request.Action)
            {
                case "approve":
                    if (app.State == NationApplicationStates.Submitted)
                        newState = NationApplicationStates.UnderReview;
                    else if (app.State == NationApplicationStates.UnderReview)
                        newState = NationApplicationStates.Validated;
                    else
                        return BadRequest(new NationAdminReviewResponse { Success = false, Message = $"Cannot approve from state {app.State}" });
                    break;
                case "reject":
                    newState = NationApplicationStates.Rejected;
                    break;
                case "request_info":
                    app.ReviewNotes = request.ReviewNotes;
                    app.ReviewerId = request.ReviewerId;
                    app.ReviewerTeam = request.ReviewerTeam;
                    app.UpdatedAt = DateTime.UtcNow;
                    await _db.SaveChangesAsync();
                    return Ok(new NationAdminReviewResponse { Success = true, ApplicationId = app.ApplicationId, NewState = app.State, Message = "Information requested" });
                default:
                    return BadRequest(new NationAdminReviewResponse { Success = false, Message = "Invalid action" });
            }

            var oldState = app.State;
            app.State = newState;
            app.ReviewerId = request.ReviewerId;
            app.ReviewerTeam = request.ReviewerTeam;
            app.ReviewNotes = request.ReviewNotes;
            app.RejectionReason = request.RejectionReason;
            app.ReviewedAt = DateTime.UtcNow;
            app.UpdatedAt = DateTime.UtcNow;
            if (newState == NationApplicationStates.Validated) app.ValidatedAt = DateTime.UtcNow;

            _db.CountryApplicationStateTransitions.Add(new CountryApplicationStateTransitionEntity
            {
                ApplicationId = request.ApplicationId,
                FromState = oldState,
                ToState = newState,
                TriggeredBy = request.ReviewerId,
                Reason = request.Action == "reject" ? request.RejectionReason ?? "Rejected" : "Approved by reviewer",
                AuditHash = _securityService.ComputeAuditHash($"{request.ApplicationId}:{oldState}:{newState}:{request.ReviewerId}")
            });

            _db.CountryApplicationAuditEvents.Add(new CountryApplicationAuditEventEntity
            {
                ApplicationId = request.ApplicationId,
                EventType = $"country_application_{request.Action}",
                Actor = request.ReviewerId,
                EventData = JsonSerializer.Serialize(new { action = request.Action, reviewerTeam = request.ReviewerTeam, notes = request.ReviewNotes }),
                IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown"
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordReview(request.ApplicationId, request.ReviewerId, request.Action);
            _telemetry.RecordStateTransition(request.ApplicationId, oldState, newState);

            return Ok(new NationAdminReviewResponse
            {
                Success = true,
                ApplicationId = request.ApplicationId,
                NewState = newState,
                Message = $"Country application {request.Action}d successfully"
            });
        }

        private async Task<IActionResult> ReviewKingdomApplication(NationAdminReviewRequest request)
        {
            var app = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == request.ApplicationId);
            if (app == null)
                return NotFound(new NationAdminReviewResponse { Success = false, Message = "Application not found" });

            string newState;
            switch (request.Action)
            {
                case "approve":
                    if (app.State == NationApplicationStates.Submitted)
                        newState = NationApplicationStates.UnderReview;
                    else if (app.State == NationApplicationStates.UnderReview)
                        newState = NationApplicationStates.Validated;
                    else
                        return BadRequest(new NationAdminReviewResponse { Success = false, Message = $"Cannot approve from state {app.State}" });
                    break;
                case "approve_gov":
                    app.GovApprovalStatus = "approved";
                    app.GovApproverId = request.ReviewerId;
                    app.GovApprovedAt = DateTime.UtcNow;
                    app.UpdatedAt = DateTime.UtcNow;
                    await _db.SaveChangesAsync();
                    _telemetry.RecordReview(request.ApplicationId, request.ReviewerId, "approve_gov");
                    return Ok(new NationAdminReviewResponse { Success = true, ApplicationId = app.ApplicationId, NewState = app.State, Message = "Government approval recorded" });
                case "approve_royal":
                    app.RoyalApprovalStatus = "approved";
                    app.RoyalApproverId = request.ReviewerId;
                    app.RoyalApprovedAt = DateTime.UtcNow;
                    app.UpdatedAt = DateTime.UtcNow;
                    await _db.SaveChangesAsync();
                    _telemetry.RecordReview(request.ApplicationId, request.ReviewerId, "approve_royal");
                    return Ok(new NationAdminReviewResponse { Success = true, ApplicationId = app.ApplicationId, NewState = app.State, Message = "Royal approval recorded" });
                case "reject":
                    newState = NationApplicationStates.Rejected;
                    break;
                case "request_info":
                    app.ReviewNotes = request.ReviewNotes;
                    app.ReviewerId = request.ReviewerId;
                    app.ReviewerTeam = request.ReviewerTeam;
                    app.UpdatedAt = DateTime.UtcNow;
                    await _db.SaveChangesAsync();
                    return Ok(new NationAdminReviewResponse { Success = true, ApplicationId = app.ApplicationId, NewState = app.State, Message = "Information requested" });
                default:
                    return BadRequest(new NationAdminReviewResponse { Success = false, Message = "Invalid action" });
            }

            if (newState == NationApplicationStates.Validated && app.DualControlRequired)
            {
                if (app.GovApprovalStatus != "approved" || app.RoyalApprovalStatus != "approved")
                {
                    return BadRequest(new NationAdminReviewResponse
                    {
                        Success = false,
                        Message = $"Kingdom validation requires dual control: gov={app.GovApprovalStatus}, royal={app.RoyalApprovalStatus}"
                    });
                }
            }

            var oldState = app.State;
            app.State = newState;
            app.ReviewerId = request.ReviewerId;
            app.ReviewerTeam = request.ReviewerTeam;
            app.ReviewNotes = request.ReviewNotes;
            app.RejectionReason = request.RejectionReason;
            app.ReviewedAt = DateTime.UtcNow;
            app.UpdatedAt = DateTime.UtcNow;
            if (newState == NationApplicationStates.Validated) app.ValidatedAt = DateTime.UtcNow;

            _db.KingdomApplicationStateTransitions.Add(new KingdomApplicationStateTransitionEntity
            {
                ApplicationId = request.ApplicationId,
                FromState = oldState,
                ToState = newState,
                TriggeredBy = request.ReviewerId,
                ApprovalChain = app.DualControlRequired ? "government+royal" : "government",
                Reason = request.Action == "reject" ? request.RejectionReason ?? "Rejected" : "Approved",
                AuditHash = _securityService.ComputeAuditHash($"{request.ApplicationId}:{oldState}:{newState}:{request.ReviewerId}")
            });

            _db.KingdomApplicationAuditEvents.Add(new KingdomApplicationAuditEventEntity
            {
                ApplicationId = request.ApplicationId,
                EventType = $"kingdom_application_{request.Action}",
                Actor = request.ReviewerId,
                ActorChain = request.ReviewerTeam?.Contains("Royal") == true ? "royal" : "government",
                EventData = JsonSerializer.Serialize(new
                {
                    action = request.Action,
                    reviewerTeam = request.ReviewerTeam,
                    govApproval = app.GovApprovalStatus,
                    royalApproval = app.RoyalApprovalStatus
                }),
                IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown"
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordReview(request.ApplicationId, request.ReviewerId, request.Action);
            _telemetry.RecordStateTransition(request.ApplicationId, oldState, newState);

            return Ok(new NationAdminReviewResponse
            {
                Success = true,
                ApplicationId = request.ApplicationId,
                NewState = newState,
                Message = $"Kingdom application {request.Action}d successfully"
            });
        }

        /// <summary>
        /// Get Risk Score.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("risk/{applicationId}")]
        public async Task<IActionResult> GetRiskScore(string applicationId, [FromQuery] string entityType = "country")
        {
            if (entityType == "country")
            {
                var app = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app == null) return NotFound();
                return Ok(new { applicationId, entityType, riskScore = app.RiskScore, validationStatus = app.ValidationStatus });
            }
            else
            {
                var app = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app == null) return NotFound();
                return Ok(new { applicationId, entityType, riskScore = app.RiskScore, validationStatus = app.ValidationStatus });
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
        [HttpGet("audit/{applicationId}")]
        public async Task<IActionResult> GetAuditTrail(string applicationId, [FromQuery] string entityType = "country")
        {
            if (entityType == "country")
            {
                var events = await _db.CountryApplicationAuditEvents
                    .Where(e => e.ApplicationId == applicationId)
                    .OrderByDescending(e => e.OccurredAt)
                    .ToListAsync();
                return Ok(events);
            }
            else
            {
                var events = await _db.KingdomApplicationAuditEvents
                    .Where(e => e.ApplicationId == applicationId)
                    .OrderByDescending(e => e.OccurredAt)
                    .ToListAsync();
                return Ok(events);
            }
        }
    }
}
