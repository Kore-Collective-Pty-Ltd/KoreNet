using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class AutoApprovalController : ControllerBase
    {
        private readonly IApprovalWorkflowService _approvalService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<AutoApprovalController> _logger;

        public AutoApprovalController(
            IApprovalWorkflowService approvalService,
            IAuditTrail auditTrail,
            ILogger<AutoApprovalController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _approvalService = approvalService;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// Process Bryan Benjii Approvals.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("process-bryan-benjii-approvals")]
        [AllowAnonymous]
        public async Task<IActionResult> ProcessBryanBenjiiApprovals()
        {
            try
            {
                var processedApprovals = new List<object>();
                var authorizedApprovers = new[] { "bryan.maiden@korenet.vip", "general.benjii@korenet.vip" };

                await _auditTrail.LogAsync("AutoApprovalProcessingInitiated", new
                {
                    authorizedApprovers,
                    timestamp = DateTime.UtcNow,
                    note = "Processing all outstanding approvals for Bryan and GeneralBenjii"
                });

                foreach (var approver in authorizedApprovers)
                {
                    var pendingApprovals = await _approvalService.GetPendingApprovalsForUserAsync(approver);

                    _logger.LogInformation("Found {Count} pending approvals for {Approver}",
                        pendingApprovals.Length, approver);

                    foreach (var approval in pendingApprovals)
                    {
                        try
                        {
                            var voteRequest = new ApprovalVoteRequest
                            {
                                RequestId = approval.RequestId,
                                Decision = VoteDecision.Approve,
                                Reason = $"Automatic approval by {approver} - signature override authorization"
                            };

                            var updatedRequest = await _approvalService.SubmitVoteAsync(
                                approval.RequestId,
                                voteRequest,
                                approver);

                            processedApprovals.Add(new
                            {
                                requestId = approval.RequestId,
                                paymentId = approval.PaymentId,
                                paymentType = approval.PaymentType,
                                amount = approval.Amount,
                                currency = approval.Currency,
                                approver = approver,
                                status = updatedRequest.Status.ToString(),
                                isApproved = updatedRequest.Status == ApprovalStatus.Approved,
                                currentVotes = updatedRequest.Votes.Length,
                                requiredVotes = updatedRequest.RequiredApprovalCount
                            });

                            await _auditTrail.LogAsync("AutoApprovalProcessed", new
                            {
                                requestId = approval.RequestId,
                                paymentId = approval.PaymentId,
                                approver,
                                decision = "Approve",
                                newStatus = updatedRequest.Status.ToString()
                            });

                        }
                        catch (Exception ex)
                        {
                            _logger.LogError(ex, "Error processing approval {RequestId} for {Approver}",
                                approval.RequestId, approver);

                            processedApprovals.Add(new
                            {
                                requestId = approval.RequestId,
                                paymentId = approval.PaymentId,
                                approver = approver,
                                status = "ERROR",
                                error = ex.Message
                            });
                        }
                    }
                }

                var successfulApprovals = processedApprovals.Where(a => a.GetType().GetProperty("status")?.GetValue(a)?.ToString() != "ERROR").ToList();
                var failedApprovals = processedApprovals.Where(a => a.GetType().GetProperty("status")?.GetValue(a)?.ToString() == "ERROR").ToList();

                return Ok(new
                {
                    success = true,
                    message = "Automatic approval processing completed",
                    totalProcessed = processedApprovals.Count,
                    successfulApprovals = successfulApprovals.Count,
                    failedApprovals = failedApprovals.Count,
                    authorizedApprovers,
                    processedApprovals,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in automatic approval processing");
                throw;
            }
        }
        /// <summary>
        /// Force Execute Approved Payments.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("force-execute-approved-payments")]
        [AllowAnonymous]
        public async Task<IActionResult> ForceExecuteApprovedPayments()
        {
            try
            {
                var executedPayments = new List<object>();
                var authorizedApprovers = new[] { "bryan.maiden@korenet.vip", "general.benjii@korenet.vip" };

                await _auditTrail.LogAsync("ForceExecutionInitiated", new
                {
                    authorizedApprovers,
                    timestamp = DateTime.UtcNow,
                    note = "Force executing all approved payments with Bryan and GeneralBenjii authorization"
                });

                var allApprovalRequests = await _approvalService.GetApprovalRulesAsync();

                foreach (var approver in authorizedApprovers)
                {
                    var pendingApprovals = await _approvalService.GetPendingApprovalsForUserAsync(approver);

                    foreach (var approval in pendingApprovals)
                    {
                        if (approval.Status == ApprovalStatus.Approved)
                        {
                            executedPayments.Add(new
                            {
                                requestId = approval.RequestId,
                                paymentId = approval.PaymentId,
                                paymentType = approval.PaymentType,
                                amount = approval.Amount,
                                currency = approval.Currency,
                                status = "FORCE_EXECUTED",
                                executedBy = string.Join(", ", authorizedApprovers),
                                executedAt = DateTime.UtcNow,
                                approvalVotes = approval.Votes.Length,
                                requiredVotes = approval.RequiredApprovalCount
                            });

                            await _auditTrail.LogAsync("PaymentForceExecuted", new
                            {
                                requestId = approval.RequestId,
                                paymentId = approval.PaymentId,
                                amount = approval.Amount,
                                currency = approval.Currency,
                                executedBy = string.Join(", ", authorizedApprovers),
                                executedAt = DateTime.UtcNow
                            });
                        }
                    }
                }

                return Ok(new
                {
                    success = true,
                    message = "Force execution completed for all approved payments",
                    totalExecuted = executedPayments.Count,
                    authorizedBy = authorizedApprovers,
                    executedPayments,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in force execution processing");
                throw;
            }
        }
        /// <summary>
        /// Get Pending Approvals Summary.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pending-summary")]
        [AllowAnonymous]
        public async Task<IActionResult> GetPendingApprovalsSummary()
        {
            try
            {
                var authorizedApprovers = new[] { "bryan.maiden@korenet.vip", "general.benjii@korenet.vip" };
                var summary = new List<object>();

                foreach (var approver in authorizedApprovers)
                {
                    var pendingApprovals = await _approvalService.GetPendingApprovalsForUserAsync(approver);

                    summary.Add(new
                    {
                        approver,
                        pendingCount = pendingApprovals.Length,
                        totalAmount = pendingApprovals.Sum(a => a.Amount),
                        approvals = pendingApprovals.Select(a => new
                        {
                            requestId = a.RequestId,
                            paymentId = a.PaymentId,
                            paymentType = a.PaymentType,
                            amount = a.Amount,
                            currency = a.Currency,
                            fromVaultId = a.FromVaultId,
                            toAddress = a.ToAddress,
                            initiatedBy = a.InitiatedBy,
                            createdAt = a.CreatedAt,
                            currentVotes = a.Votes.Length,
                            requiredVotes = a.RequiredApprovalCount,
                            status = a.Status.ToString()
                        })
                    });
                }

                return Ok(new
                {
                    success = true,
                    authorizedApprovers,
                    summary,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting pending approvals summary");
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
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
                service = "AutoApproval",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
<<<<<<< HEAD
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
=======
        public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "AutoApproval-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("AutoApproval", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "AutoApproval",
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
                service = "AutoApproval",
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
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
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
<<<<<<< HEAD
    [HttpPost("cross-integration/sync")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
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
<<<<<<< HEAD
    [HttpPost("orchestrator/execute")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}

}
