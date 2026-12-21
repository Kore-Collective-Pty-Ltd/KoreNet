using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Entities.UnifiedOnboarding;
using KoreNet.API.Onboarding.Engine;
using KoreNet.API.Onboarding.Models;
using KoreNet.API.Onboarding.Negotiation;
using KoreNet.API.Onboarding.Policies;
using KoreNet.API.Onboarding.Reporting;
using KoreNet.API.Onboarding.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Onboarding.Controllers
{
    [ApiController]
    [Route("api/onboarding")]
    public class UnifiedOnboardingController : ControllerBase
    {
        private readonly IOnboardingCaseService _caseService;
        private readonly IOnboardingStateMachine _stateMachine;
        private readonly IOnboardingOrchestrationSecurityService _security;
        private readonly IStepEngine _stepEngine;
        private readonly ICapabilityNegotiationEngine _negotiationEngine;
        private readonly ICrossIntegrationNegotiator _crossIntegrationNegotiator;
        private readonly IOnboardingPolicyEngine _policyEngine;
        private readonly IOnboardingReportingService _reportingService;
        private readonly IOnboardingObservabilityService _observability;
        private readonly ILogger<UnifiedOnboardingController> _logger;

        public UnifiedOnboardingController(
            IOnboardingCaseService caseService,
            IOnboardingStateMachine stateMachine,
            IOnboardingOrchestrationSecurityService security,
            IStepEngine stepEngine,
            ICapabilityNegotiationEngine negotiationEngine,
            ICrossIntegrationNegotiator crossIntegrationNegotiator,
            IOnboardingPolicyEngine policyEngine,
            IOnboardingReportingService reportingService,
            IOnboardingObservabilityService observability,
            ILogger<UnifiedOnboardingController> logger)
        {
            _caseService = caseService;
            _stateMachine = stateMachine;
            _security = security;
            _stepEngine = stepEngine;
            _negotiationEngine = negotiationEngine;
            _crossIntegrationNegotiator = crossIntegrationNegotiator;
            _policyEngine = policyEngine;
            _reportingService = reportingService;
            _observability = observability;
            _logger = logger;
        }

        /// <summary>
        /// Create Case.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("case")]
        public async Task<IActionResult> CreateCase([FromBody] CreateOnboardingCaseRequest request)
        {
            var clientIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";

            if (!_security.ValidateTimestampWindow(request.Timestamp))
                return BadRequest(new { success = false, message = "Request timestamp outside allowed window" });

            if (!_security.ValidateReplayProtection(request.IdempotencyKey))
                return Conflict(new { success = false, message = "Duplicate request detected" });

            if (!await _security.CheckRateLimitAsync(clientIp))
                return StatusCode(429, new { success = false, message = "Rate limit exceeded" });

            if (!await _security.CheckIdempotencyAsync(request.IdempotencyKey))
            {
                var existingCaseId = await _security.GetIdempotentCaseIdAsync(request.IdempotencyKey);
                return Conflict(new { success = false, message = "Case already exists for this idempotency key", caseId = existingCaseId });
            }

            // Validate over the canonical form of the payload object exactly as it
            // arrived on the wire — re-serializing the bound model would make validity
            // depend on System.Text.Json layout details no off-platform signer can
            // reproduce. The canonicalization matches the LICK signers byte-for-byte.
            string signedPayload;
            try
            {
                signedPayload = await ExtractCanonicalPayload();
            }
            catch (InvalidOperationException)
            {
                return BadRequest(new { success = false, message = "Invalid payload signature" });
            }
            var signatureValid = await _security.ValidateSignatureAsync(
                signedPayload, request.Signature, request.Timestamp.ToString());
            if (!signatureValid)
                return BadRequest(new { success = false, message = "Invalid payload signature" });

            var actor = HttpContext.User?.Identity?.Name ?? request.ContactEmail;
            var caseEntity = await _caseService.CreateCaseAsync(request, clientIp, actor);
            await _security.RecordIdempotencyAsync(request.IdempotencyKey, caseEntity.CaseId);

            _observability.RecordStateTransition(
                request.EntityType.ToString(), "NONE", OnboardingState.DRAFT.ToString());

            return Ok(new OnboardingCaseResponse
            {
                Success = true,
                CaseId = caseEntity.CaseId,
                EntityType = caseEntity.EntityType.ToString(),
                TargetPlatforms = DeserializePlatforms(caseEntity.TargetPlatforms),
                State = caseEntity.State.ToString(),
                RiskScore = caseEntity.RiskScore,
                RiskTier = caseEntity.RiskTier.ToString(),
                EntityName = caseEntity.EntityName,
                TrackingUrl = $"/api/onboarding/{caseEntity.CaseId}/status",
                Message = "Onboarding case created successfully",
                CreatedAt = caseEntity.CreatedAt
            });
        }

        /// <summary>
        /// Submit Case.
        /// </summary>
        /// <param name="caseId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{caseId}/submit")]
        public async Task<IActionResult> SubmitCase(string caseId, [FromBody] SubmitCaseRequest request)
        {
            var caseEntity = await _caseService.GetCaseAsync(caseId);
            if (caseEntity == null)
                return NotFound(new { success = false, message = "Case not found" });

            if (!_stateMachine.CanTransition(caseEntity.State, OnboardingState.SUBMITTED))
                return BadRequest(new { success = false, message = $"Cannot submit case in state {caseEntity.State}" });

            var actor = HttpContext.User?.Identity?.Name ?? caseEntity.Owner;
            var previousState = caseEntity.State;
            caseEntity = await _caseService.TransitionStateAsync(
                caseId, OnboardingState.SUBMITTED, "Case submitted for review", actor, request.Signature);

            _observability.RecordStateTransition(
                caseEntity.EntityType.ToString(), previousState.ToString(), OnboardingState.SUBMITTED.ToString());

            caseEntity = await _caseService.TransitionStateAsync(
                caseId, OnboardingState.VALIDATING, "Automatic validation started", "system");

            var pipelineResult = await _stepEngine.ExecutePipelineAsync(caseId);

            if (pipelineResult.Success)
            {
                caseEntity = await _caseService.TransitionStateAsync(
                    caseId, OnboardingState.UNDER_REVIEW, "Validation passed, pending review", "system");
            }

            return Ok(new OnboardingCaseResponse
            {
                Success = true,
                CaseId = caseEntity.CaseId,
                State = caseEntity.State.ToString(),
                EntityType = caseEntity.EntityType.ToString(),
                EntityName = caseEntity.EntityName,
                RiskScore = caseEntity.RiskScore,
                RiskTier = caseEntity.RiskTier.ToString(),
                Message = pipelineResult.Success
                    ? "Case submitted and validated, pending review"
                    : $"Validation issue: {pipelineResult.ErrorMessage}",
                SubmittedAt = caseEntity.SubmittedAt
            });
        }

        /// <summary>
        /// Get Status.
        /// </summary>
        /// <param name="caseId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{caseId}/status")]
        public async Task<IActionResult> GetStatus(string caseId)
        {
            var caseEntity = await _caseService.GetCaseAsync(caseId);
            if (caseEntity == null)
                return NotFound(new { success = false, message = "Case not found" });

            var stateHistory = await _caseService.GetStateHistoryAsync(caseId);
            var tasks = await _caseService.GetTasksAsync(caseId);
            var approvals = await _caseService.GetApprovalsAsync(caseId);

            NegotiationSummaryDto? negotiationSummary = null;
            if (!string.IsNullOrEmpty(caseEntity.NegotiatedCapabilitiesRef))
            {
                try
                {
                    var caps = JsonSerializer.Deserialize<List<string>>(caseEntity.NegotiatedCapabilitiesRef);
                    negotiationSummary = new NegotiationSummaryDto
                    {
                        AcceptedCapabilities = caps ?? new(),
                        ContractVersion = caseEntity.CapabilityContractRef,
                        IsSigned = !string.IsNullOrEmpty(caseEntity.CapabilityContractRef)
                    };
                }
                catch { }
            }

            return Ok(new OnboardingCaseStatusResponse
            {
                Success = true,
                CaseId = caseEntity.CaseId,
                EntityType = caseEntity.EntityType.ToString(),
                State = caseEntity.State.ToString(),
                RiskScore = caseEntity.RiskScore,
                RiskTier = caseEntity.RiskTier.ToString(),
                EntityName = caseEntity.EntityName,
                StateHistory = stateHistory.Select(e => new StateEventDto
                {
                    FromState = e.FromState.ToString(),
                    ToState = e.ToState.ToString(),
                    Reason = e.Reason,
                    Actor = e.Actor,
                    TransitionedAt = e.TransitionedAt
                }).ToList(),
                Tasks = tasks.Select(t => new TaskStatusDto
                {
                    TaskId = t.TaskId,
                    StepName = t.StepName,
                    StepOrder = t.StepOrder,
                    Status = t.Status,
                    RetryCount = t.RetryCount,
                    StartedAt = t.StartedAt,
                    CompletedAt = t.CompletedAt
                }).ToList(),
                Approvals = approvals.Select(a => new ApprovalDto
                {
                    ApprovalType = a.ApprovalType,
                    Approver = a.Approver,
                    Decision = a.Decision,
                    Reason = a.Reason,
                    DecidedAt = a.DecidedAt
                }).ToList(),
                NegotiationSummary = negotiationSummary,
                CreatedAt = caseEntity.CreatedAt,
                UpdatedAt = caseEntity.UpdatedAt
            });
        }

        /// <summary>
        /// Approve Case.
        /// </summary>
        /// <param name="caseId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{caseId}/approve")]
        public async Task<IActionResult> ApproveCase(string caseId, [FromBody] ApproveCaseRequest request)
        {
            var caseEntity = await _caseService.GetCaseAsync(caseId);
            if (caseEntity == null)
                return NotFound(new { success = false, message = "Case not found" });

            var actor = HttpContext.User?.Identity?.Name ?? "reviewer";

            var policyResult = await _policyEngine.EvaluateAsync(
                caseEntity, "approve", new Dictionary<string, object>());
            if (!policyResult.Allowed)
            {
                var blockingViolations = policyResult.Violations.Where(v => v.IsBlocking).ToList();
                return BadRequest(new
                {
                    success = false,
                    message = "Policy violations prevent approval",
                    violations = blockingViolations.Select(v => new { v.PolicyId, v.Description, v.Severity })
                });
            }

            var approval = await _caseService.RecordApprovalAsync(caseId, request, actor);

            OnboardingState targetState;
            string message;

            if (request.Decision.Equals("approved", StringComparison.OrdinalIgnoreCase))
            {
                targetState = OnboardingState.APPROVED;
                message = "Case approved";
            }
            else if (request.Decision.Equals("rejected", StringComparison.OrdinalIgnoreCase))
            {
                targetState = OnboardingState.REJECTED;
                message = "Case rejected";
            }
            else
            {
                targetState = OnboardingState.ON_HOLD;
                message = "Case placed on hold";
            }

            if (_stateMachine.CanTransition(caseEntity.State, targetState))
            {
                caseEntity = await _caseService.TransitionStateAsync(
                    caseId, targetState, $"{request.Decision}: {request.Reason}", actor, request.Signature);
            }

            return Ok(new OnboardingApproveResponse
            {
                Success = true,
                CaseId = caseId,
                State = caseEntity.State.ToString(),
                Decision = request.Decision,
                Message = message
            });
        }

        /// <summary>
        /// Negotiate Case.
        /// </summary>
        /// <param name="caseId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{caseId}/negotiate")]
        public async Task<IActionResult> NegotiateCase(string caseId, [FromBody] NegotiateCaseRequest request)
        {
            var caseEntity = await _caseService.GetCaseAsync(caseId);
            if (caseEntity == null)
                return NotFound(new { success = false, message = "Case not found" });

            if (caseEntity.State != OnboardingState.UNDER_REVIEW
                && caseEntity.State != OnboardingState.NEGOTIATING)
            {
                return BadRequest(new { success = false, message = $"Cannot negotiate in state {caseEntity.State}" });
            }

            if (caseEntity.State == OnboardingState.UNDER_REVIEW
                && _stateMachine.CanTransition(caseEntity.State, OnboardingState.NEGOTIATING))
            {
                var actor = HttpContext.User?.Identity?.Name ?? caseEntity.Owner;
                caseEntity = await _caseService.TransitionStateAsync(
                    caseId, OnboardingState.NEGOTIATING, "Capability negotiation started", actor);
            }

            var contract = await _negotiationEngine.NegotiateAsync(
                caseEntity, request.RequestedCapabilities, request.ConstraintOverrides);

            await _negotiationEngine.GenerateUpgradeRoadmapAsync(caseId, contract);
            await _negotiationEngine.GenerateRiskImpactReportAsync(caseId, contract);

            return Ok(new OnboardingNegotiateResponse
            {
                Success = true,
                CaseId = caseId,
                State = caseEntity.State.ToString(),
                NegotiationResult = new NegotiationSummaryDto
                {
                    AcceptedCapabilities = contract.AcceptedCapabilities,
                    DeniedCapabilities = contract.DeniedCapabilities.Select(d => new CapabilityDenialDto
                    {
                        Capability = d.Capability,
                        Reason = d.Reason
                    }).ToList(),
                    RequiredUpgrades = contract.RequiredUpgrades,
                    ContractVersion = contract.Version,
                    IsSigned = contract.IsSigned
                },
                Message = "Capability negotiation completed"
            });
        }

        /// <summary>
        /// Provision Case.
        /// </summary>
        /// <param name="caseId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{caseId}/provision")]
        public async Task<IActionResult> ProvisionCase(string caseId, [FromBody] ProvisionCaseRequest request)
        {
            var caseEntity = await _caseService.GetCaseAsync(caseId);
            if (caseEntity == null)
                return NotFound(new { success = false, message = "Case not found" });

            var policyResult = await _policyEngine.EvaluateAsync(
                caseEntity, "provision", new Dictionary<string, object>());
            if (!policyResult.Allowed)
            {
                return BadRequest(new
                {
                    success = false,
                    message = "Policy violations prevent provisioning",
                    violations = policyResult.Violations.Where(v => v.IsBlocking)
                        .Select(v => new { v.PolicyId, v.Description })
                });
            }

            if (!_stateMachine.CanTransition(caseEntity.State, OnboardingState.PROVISIONING))
            {
                return BadRequest(new { success = false, message = $"Cannot provision in state {caseEntity.State}" });
            }

            var actor = HttpContext.User?.Identity?.Name ?? caseEntity.Owner;
            caseEntity = await _caseService.TransitionStateAsync(
                caseId, OnboardingState.PROVISIONING, "Provisioning started", actor, request.Signature);

            var pipelineResult = await _stepEngine.ExecutePipelineAsync(caseId);

            if (pipelineResult.Success)
            {
                caseEntity = await _caseService.TransitionStateAsync(
                    caseId, OnboardingState.INTEGRATING, "Provisioning completed, integrating", "system");

                caseEntity = await _caseService.TransitionStateAsync(
                    caseId, OnboardingState.VERIFYING, "Integration completed, verifying", "system");

                caseEntity = await _caseService.TransitionStateAsync(
                    caseId, OnboardingState.ACTIVATED, "All gates passed, tenant activated", "system");
            }

            var tasks = await _caseService.GetTasksAsync(caseId);

            return Ok(new OnboardingProvisionResponse
            {
                Success = pipelineResult.Success,
                CaseId = caseId,
                State = caseEntity.State.ToString(),
                ProvisioningTasks = tasks.Select(t => new TaskStatusDto
                {
                    TaskId = t.TaskId,
                    StepName = t.StepName,
                    StepOrder = t.StepOrder,
                    Status = t.Status,
                    RetryCount = t.RetryCount,
                    StartedAt = t.StartedAt,
                    CompletedAt = t.CompletedAt
                }).ToList(),
                Message = pipelineResult.Success
                    ? "Provisioning completed, tenant activated"
                    : $"Provisioning failed at step: {pipelineResult.FailedStep}"
            });
        }

        /// <summary>
        /// Rollback Case.
        /// </summary>
        /// <param name="caseId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{caseId}/rollback")]
        public async Task<IActionResult> RollbackCase(string caseId, [FromBody] RollbackCaseRequest request)
        {
            var caseEntity = await _caseService.GetCaseAsync(caseId);
            if (caseEntity == null)
                return NotFound(new { success = false, message = "Case not found" });

            if (!_stateMachine.CanTransition(caseEntity.State, OnboardingState.ROLLED_BACK))
            {
                return BadRequest(new { success = false, message = $"Cannot rollback from state {caseEntity.State}" });
            }

            var actor = HttpContext.User?.Identity?.Name ?? caseEntity.Owner;
            var rollbackResult = await _stepEngine.ExecuteRollbackAsync(caseId);

            caseEntity = await _caseService.TransitionStateAsync(
                caseId, OnboardingState.ROLLED_BACK, request.Reason, actor, request.Signature);

            var tasks = await _caseService.GetTasksAsync(caseId);

            return Ok(new OnboardingRollbackResponse
            {
                Success = rollbackResult.Success,
                CaseId = caseId,
                State = caseEntity.State.ToString(),
                CompensationTasks = tasks.Where(t => t.CompensationStatus != "none").Select(t => new TaskStatusDto
                {
                    TaskId = t.TaskId,
                    StepName = t.StepName,
                    StepOrder = t.StepOrder,
                    Status = t.CompensationStatus,
                    RetryCount = t.RetryCount,
                    StartedAt = t.StartedAt,
                    CompletedAt = t.CompletedAt
                }).ToList(),
                Message = rollbackResult.Success
                    ? "Rollback completed successfully"
                    : $"Rollback partially failed at step: {rollbackResult.FailedStep}"
            });
        }

        // CaseIds are composite "{date}/{time}-{guid}" values containing a '/',
        // which cannot bind to a single {caseId} route segment — such requests fall
        // through to the YARP /api catch-all and 404 at FastAPI. These split-segment
        // routes reassemble the id and delegate to the canonical actions.
        [HttpPost("{caseKey1}/{caseKey2}/submit")]
        public Task<IActionResult> SubmitCaseSplit(string caseKey1, string caseKey2, [FromBody] SubmitCaseRequest request)
            => SubmitCase($"{caseKey1}/{caseKey2}", request);

        [HttpGet("{caseKey1}/{caseKey2}/status")]
        public Task<IActionResult> GetStatusSplit(string caseKey1, string caseKey2)
            => GetStatus($"{caseKey1}/{caseKey2}");

        [HttpPost("{caseKey1}/{caseKey2}/approve")]
        public Task<IActionResult> ApproveCaseSplit(string caseKey1, string caseKey2, [FromBody] ApproveCaseRequest request)
            => ApproveCase($"{caseKey1}/{caseKey2}", request);

        [HttpPost("{caseKey1}/{caseKey2}/negotiate")]
        public Task<IActionResult> NegotiateCaseSplit(string caseKey1, string caseKey2, [FromBody] NegotiateCaseRequest request)
            => NegotiateCase($"{caseKey1}/{caseKey2}", request);

        [HttpPost("{caseKey1}/{caseKey2}/provision")]
        public Task<IActionResult> ProvisionCaseSplit(string caseKey1, string caseKey2, [FromBody] ProvisionCaseRequest request)
            => ProvisionCase($"{caseKey1}/{caseKey2}", request);

        [HttpPost("{caseKey1}/{caseKey2}/rollback")]
        public Task<IActionResult> RollbackCaseSplit(string caseKey1, string caseKey2, [FromBody] RollbackCaseRequest request)
            => RollbackCase($"{caseKey1}/{caseKey2}", request);

        /// <summary>
        /// Negotiate Cross Integration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/negotiate")]
        public async Task<IActionResult> NegotiateCrossIntegration([FromBody] CrossIntegrationRequest request)
        {
            try
            {
                var contract = await _crossIntegrationNegotiator.NegotiateAsync(request);
                return Ok(new { success = true, contract });
            }
            catch (InvalidOperationException ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        /// <summary>
        /// Accept Cross Integration.
        /// </summary>
        /// <param name="contractId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/{contractId}/accept")]
        public async Task<IActionResult> AcceptCrossIntegration(
            string contractId, [FromBody] AcceptCrossIntegrationRequest request)
        {
            try
            {
                var contract = await _crossIntegrationNegotiator.AcceptAsync(
                    contractId, request.AcceptorCaseId, request.Signature);
                return Ok(new { success = true, contract });
            }
            catch (InvalidOperationException ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        /// <summary>
        /// Get Pipeline Kpis.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pipeline/kpis")]
        public async Task<IActionResult> GetPipelineKpis()
        {
            var kpis = await _reportingService.GetPipelineKpisAsync();
            return Ok(new { success = true, kpis });
        }

        /// <summary>
        /// Get Integration Health.
        /// </summary>
        /// <param name="caseId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{caseId}/integration-health")]
        public async Task<IActionResult> GetIntegrationHealth(string caseId)
        {
            try
            {
                var health = await _reportingService.GetIntegrationHealthAsync(caseId);
                return Ok(new { success = true, health });
            }
            catch (InvalidOperationException ex)
            {
                return NotFound(new { success = false, message = ex.Message });
            }
        }

        /// <summary>
        /// Get Go Live Readiness.
        /// </summary>
        /// <param name="caseId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{caseId}/go-live-readiness")]
        public async Task<IActionResult> GetGoLiveReadiness(string caseId)
        {
            try
            {
                var readiness = await _reportingService.GetGoLiveReadinessAsync(caseId);
                return Ok(new { success = true, readiness });
            }
            catch (InvalidOperationException ex)
            {
                return NotFound(new { success = false, message = ex.Message });
            }
        }

        /// <summary>
        /// Get Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        public async Task<IActionResult> GetMetrics()
        {
            var metrics = await _observability.GetMetricsSnapshotAsync();
            return Ok(new { success = true, metrics });
        }

        /// <summary>
        /// Get Pending Review.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pending-review")]
        public async Task<IActionResult> GetPendingReview()
        {
            var cases = await _reportingService.GetCasesPendingReviewAsync();
            return Ok(new
            {
                success = true,
                count = cases.Count,
                cases = cases.Select(c => new
                {
                    c.CaseId,
                    EntityType = c.EntityType.ToString(),
                    c.EntityName,
                    State = c.State.ToString(),
                    c.RiskScore,
                    RiskTier = c.RiskTier.ToString(),
                    c.SubmittedAt,
                    c.CreatedAt
                })
            });
        }

        private static List<string> DeserializePlatforms(string json)
        {
            try { return JsonSerializer.Deserialize<List<string>>(json) ?? new(); }
            catch { return new(); }
        }

        private async System.Threading.Tasks.Task<string> ExtractCanonicalPayload()
        {
            if (!Request.Body.CanSeek)
                throw new InvalidOperationException("request body is not re-readable");
            Request.Body.Position = 0;
            string raw;
            using (var reader = new System.IO.StreamReader(Request.Body, leaveOpen: true))
            {
                raw = await reader.ReadToEndAsync();
                Request.Body.Position = 0;
            }
            if (string.IsNullOrEmpty(raw))
                throw new InvalidOperationException("request body is empty");
            using var doc = JsonDocument.Parse(raw);
            foreach (var prop in doc.RootElement.EnumerateObject())
            {
                if (string.Equals(prop.Name, "payload", StringComparison.OrdinalIgnoreCase))
                {
                    // Canonicalize the payload subtree exactly as the off-platform signer
                    // does — compact separators, document order, no re-layout.
                    return KoreNet.API.Services.BankOnboarding.OnboardingSecurityService
                        .CanonicalizeForSigning(prop.Value.GetRawText());
                }
            }
            throw new InvalidOperationException("payload property not found");
        }
    }

    public class AcceptCrossIntegrationRequest
    {
        public string AcceptorCaseId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
    }
}
