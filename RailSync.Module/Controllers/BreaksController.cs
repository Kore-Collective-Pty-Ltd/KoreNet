using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using RailSync.Module.Entities;
using RailSync.Module.Reconciliation;
using RailSync.Module.Services;

namespace RailSync.Module.Controllers
{
    /// <summary>
    /// Breaks Controller - APIs for reconciliation break management.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [ApiController]
    [Route("api/breaks")]
    public class BreaksController : ControllerBase
    {
        private readonly IBreakWorkflowService _breakWorkflowService;
        private readonly IBreakRepository _breakRepository;
        private readonly ILogger<BreaksController> _logger;

        public BreaksController(
            IBreakWorkflowService breakWorkflowService,
            IBreakRepository breakRepository,
            ILogger<BreaksController> logger)
        {
            _breakWorkflowService = breakWorkflowService;
            _breakRepository = breakRepository;
            _logger = logger;
        }

        /// <summary>
        /// GET /breaks
        /// Query breaks with filters.
        /// </summary>
        [HttpGet]
        public async Task<ActionResult<BreakQueryResult>> GetBreaks(
            [FromQuery] string? status = null,
            [FromQuery] string? severity = null,
            [FromQuery] string? ownerQueue = null,
            [FromQuery] DateTime? openedAfter = null,
            [FromQuery] DateTime? slaDeadlineBefore = null,
            [FromQuery] int limit = 100,
            [FromQuery] int offset = 0,
            CancellationToken cancellationToken = default)
        {
            var options = new BreakQueryOptions
            {
                Status = status,
                Severity = severity,
                OwnerQueue = ownerQueue,
                OpenedAfter = openedAfter,
                SlaDeadlineBefore = slaDeadlineBefore,
                Limit = Math.Min(limit, 1000),
                Offset = offset
            };

            var result = await _breakWorkflowService.GetBreaksAsync(options, cancellationToken);
            return Ok(result);
        }

        /// <summary>
        /// GET /breaks/{id}
        /// Get break details.
        /// </summary>
        [HttpGet("{id}")]
        public async Task<ActionResult<ReconciliationBreakEntity>> GetBreak(
            Guid id,
            CancellationToken cancellationToken)
        {
            var breakEntity = await _breakRepository.GetByIdAsync(id, cancellationToken);
            if (breakEntity == null)
            {
                return NotFound(new { error = "Break not found", break_id = id });
            }

            return Ok(breakEntity);
        }

        /// <summary>
        /// POST /breaks
        /// Create a new break.
        /// </summary>
        [HttpPost]
        public async Task<ActionResult<ReconciliationBreakEntity>> CreateBreak(
            [FromBody] CreateBreakApiRequest request,
            CancellationToken cancellationToken)
        {
            var createRequest = new CreateBreakRequest
            {
                BreakType = request.BreakType,
                PaymentId = request.PaymentId,
                KoreId = request.KoreId,
                Severity = request.Severity,
                Title = request.Title,
                Description = request.Description,
                ExpectedAmount = request.ExpectedAmount,
                ActualAmount = request.ActualAmount,
                Currency = request.Currency,
                NostroAccountRef = request.NostroAccountRef,
                GlAccountRef = request.GlAccountRef,
                SubledgerAccountRef = request.SubledgerAccountRef,
                ExternalEventIds = request.ExternalEventIds,
                EvidenceBundle = request.EvidenceBundle,
                CreatedBy = request.CreatedBy ?? "API"
            };

            var breakEntity = await _breakWorkflowService.CreateBreakAsync(createRequest, cancellationToken);

            _logger.LogInformation(
                "Break created via API: {BreakId} ({BreakType}) by {CreatedBy}",
                breakEntity.BreakId,
                breakEntity.BreakType,
                createRequest.CreatedBy);

            return CreatedAtAction(nameof(GetBreak), new { id = breakEntity.Id }, breakEntity);
        }

        /// <summary>
        /// POST /breaks/{id}/resolve
        /// Resolve a break with resolution metadata.
        /// </summary>
        [HttpPost("{id}/resolve")]
        public async Task<ActionResult<ReconciliationBreakEntity>> ResolveBreak(
            Guid id,
            [FromBody] ResolveBreakApiRequest request,
            CancellationToken cancellationToken)
        {
            try
            {
                var resolveRequest = new ResolveBreakRequest
                {
                    BreakId = id,
                    ResolutionType = request.ResolutionType,
                    ResolutionNotes = request.ResolutionNotes,
                    ResolutionReference = request.ResolutionReference,
                    ResolvedBy = request.ResolvedBy
                };

                var breakEntity = await _breakWorkflowService.ResolveBreakAsync(resolveRequest, cancellationToken);

                _logger.LogInformation(
                    "Break resolved via API: {BreakId} by {ResolvedBy} with type {ResolutionType}",
                    breakEntity.BreakId,
                    request.ResolvedBy,
                    request.ResolutionType);

                return Ok(breakEntity);
            }
            catch (InvalidOperationException ex)
            {
                return NotFound(new { error = ex.Message, break_id = id });
            }
        }

        /// <summary>
        /// POST /breaks/{id}/assign
        /// Assign a break to a user.
        /// </summary>
        [HttpPost("{id}/assign")]
        public async Task<ActionResult<ReconciliationBreakEntity>> AssignBreak(
            Guid id,
            [FromBody] AssignBreakRequest request,
            CancellationToken cancellationToken)
        {
            try
            {
                var breakEntity = await _breakWorkflowService.AssignBreakAsync(
                    id,
                    request.AssignedTo,
                    request.AssignedBy,
                    cancellationToken);

                _logger.LogInformation(
                    "Break assigned via API: {BreakId} to {AssignedTo} by {AssignedBy}",
                    breakEntity.BreakId,
                    request.AssignedTo,
                    request.AssignedBy);

                return Ok(breakEntity);
            }
            catch (InvalidOperationException ex)
            {
                return NotFound(new { error = ex.Message, break_id = id });
            }
        }

        /// <summary>
        /// POST /breaks/{id}/escalate
        /// Escalate a break to higher queue.
        /// </summary>
        [HttpPost("{id}/escalate")]
        public async Task<ActionResult<ReconciliationBreakEntity>> EscalateBreak(
            Guid id,
            [FromBody] EscalateBreakRequest request,
            CancellationToken cancellationToken)
        {
            try
            {
                var breakEntity = await _breakWorkflowService.EscalateBreakAsync(
                    id,
                    request.EscalatedBy,
                    request.Reason,
                    cancellationToken);

                _logger.LogWarning(
                    "Break escalated via API: {BreakId} by {EscalatedBy}: {Reason}",
                    breakEntity.BreakId,
                    request.EscalatedBy,
                    request.Reason);

                return Ok(breakEntity);
            }
            catch (InvalidOperationException ex)
            {
                return NotFound(new { error = ex.Message, break_id = id });
            }
        }

        /// <summary>
        /// POST /breaks/{id}/status
        /// Update break status.
        /// </summary>
        [HttpPost("{id}/status")]
        public async Task<ActionResult<ReconciliationBreakEntity>> UpdateStatus(
            Guid id,
            [FromBody] UpdateStatusRequest request,
            CancellationToken cancellationToken)
        {
            try
            {
                var breakEntity = await _breakWorkflowService.UpdateStatusAsync(
                    id,
                    request.Status,
                    request.UpdatedBy,
                    request.Notes,
                    cancellationToken);

                _logger.LogInformation(
                    "Break status updated via API: {BreakId} to {Status} by {UpdatedBy}",
                    breakEntity.BreakId,
                    request.Status,
                    request.UpdatedBy);

                return Ok(breakEntity);
            }
            catch (InvalidOperationException ex)
            {
                return NotFound(new { error = ex.Message, break_id = id });
            }
        }

        /// <summary>
        /// POST /breaks/{id}/evidence
        /// Add evidence to a break.
        /// </summary>
        [HttpPost("{id}/evidence")]
        public async Task<ActionResult<ReconciliationBreakEntity>> AddEvidence(
            Guid id,
            [FromBody] AddEvidenceRequest request,
            CancellationToken cancellationToken)
        {
            try
            {
                var breakEntity = await _breakWorkflowService.AddEvidenceAsync(
                    id,
                    request.EvidenceType,
                    request.Evidence,
                    request.AddedBy,
                    cancellationToken);

                _logger.LogInformation(
                    "Evidence added to break via API: {BreakId}, type: {EvidenceType} by {AddedBy}",
                    breakEntity.BreakId,
                    request.EvidenceType,
                    request.AddedBy);

                return Ok(breakEntity);
            }
            catch (InvalidOperationException ex)
            {
                return NotFound(new { error = ex.Message, break_id = id });
            }
        }

        /// <summary>
        /// GET /breaks/statistics
        /// Get break statistics.
        /// </summary>
        [HttpGet("statistics")]
        public async Task<ActionResult<BreakStatistics>> GetStatistics(
            CancellationToken cancellationToken)
        {
            var stats = await _breakWorkflowService.GetStatisticsAsync(cancellationToken);
            return Ok(stats);
        }

        /// <summary>
        /// POST /breaks/check-sla
        /// Check and escalate SLA breaches.
        /// </summary>
        [HttpPost("check-sla")]
        public async Task<ActionResult<SlaCheckResult>> CheckSlaBreaches(
            CancellationToken cancellationToken)
        {
            var breachedBreaks = await _breakWorkflowService.CheckSlaBreachesAsync(cancellationToken);

            var result = new SlaCheckResult
            {
                BreachedCount = breachedBreaks.Count,
                BreachedBreaks = breachedBreaks.Select(b => new BreachedBreakSummary
                {
                    BreakId = b.BreakId,
                    BreakType = b.BreakType,
                    Severity = b.Severity,
                    OwnerQueue = b.OwnerQueue,
                    OpenedAt = b.OpenedAt,
                    SlaDeadline = b.SlaDeadline,
                    PaymentId = b.PaymentId,
                    KoreId = b.KoreId
                }).ToList(),
                CheckedAt = DateTime.UtcNow
            };

            if (breachedBreaks.Any())
            {
                _logger.LogWarning(
                    "SLA check found {Count} breached breaks",
                    breachedBreaks.Count);
            }

            return Ok(result);
        }

        /// <summary>
        /// POST /breaks/update-age-buckets
        /// Update age buckets for all open breaks.
        /// </summary>
        [HttpPost("update-age-buckets")]
        public async Task<ActionResult<AgeBucketUpdateResult>> UpdateAgeBuckets(
            CancellationToken cancellationToken)
        {
            var updatedCount = await _breakWorkflowService.UpdateAgeBucketsAsync(cancellationToken);

            return Ok(new AgeBucketUpdateResult
            {
                UpdatedCount = updatedCount,
                UpdatedAt = DateTime.UtcNow
            });
        }
    }

    #region Request/Response Models

    public class CreateBreakApiRequest
    {
        public string BreakType { get; set; } = string.Empty;
        public Guid? PaymentId { get; set; }
        public string? KoreId { get; set; }
        public string? Severity { get; set; }
        public string Title { get; set; } = string.Empty;
        public string? Description { get; set; }
        public decimal? ExpectedAmount { get; set; }
        public decimal? ActualAmount { get; set; }
        public string? Currency { get; set; }
        public string? NostroAccountRef { get; set; }
        public string? GlAccountRef { get; set; }
        public string? SubledgerAccountRef { get; set; }
        public List<Guid>? ExternalEventIds { get; set; }
        public object? EvidenceBundle { get; set; }
        public string? CreatedBy { get; set; }
    }

    public class ResolveBreakApiRequest
    {
        public string ResolutionType { get; set; } = string.Empty;
        public string ResolutionNotes { get; set; } = string.Empty;
        public string? ResolutionReference { get; set; }
        public string ResolvedBy { get; set; } = string.Empty;
    }

    public class AssignBreakRequest
    {
        public string AssignedTo { get; set; } = string.Empty;
        public string AssignedBy { get; set; } = string.Empty;
    }

    public class EscalateBreakRequest
    {
        public string EscalatedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class UpdateStatusRequest
    {
        public string Status { get; set; } = string.Empty;
        public string UpdatedBy { get; set; } = string.Empty;
        public string? Notes { get; set; }
    }

    public class AddEvidenceRequest
    {
        public string EvidenceType { get; set; } = string.Empty;
        public object Evidence { get; set; } = new { };
        public string AddedBy { get; set; } = string.Empty;
    }

    public class SlaCheckResult
    {
        public int BreachedCount { get; set; }
        public List<BreachedBreakSummary> BreachedBreaks { get; set; } = new();
        public DateTime CheckedAt { get; set; }
    }

    public class BreachedBreakSummary
    {
        public string BreakId { get; set; } = string.Empty;
        public string BreakType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string OwnerQueue { get; set; } = string.Empty;
        public DateTime OpenedAt { get; set; }
        public DateTime SlaDeadline { get; set; }
        public Guid? PaymentId { get; set; }
        public string? KoreId { get; set; }
    }

    public class AgeBucketUpdateResult
    {
        public int UpdatedCount { get; set; }
        public DateTime UpdatedAt { get; set; }
    }

    #endregion
}
