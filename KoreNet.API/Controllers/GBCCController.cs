using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.GBCC;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class GBCCController : ControllerBase
        {
            private readonly ILogger<GBCCController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IGBCCHandoverService _gbccService;

        public GBCCController(IGBCCHandoverService gbccService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _gbccService = gbccService;
        }
        /// <summary>
        /// Activate Handover.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("handover/activate")]
        public async Task<IActionResult> ActivateHandover(
            [FromBody] GBCCHandoverRequest request,
            CancellationToken ct)
        {
            try
            {
                if (string.IsNullOrEmpty(request.RequestedBy))
                {
                    request.RequestedBy = User.Identity?.Name ?? "system";
                }

                request.RequestId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                request.RequestedAt = DateTime.UtcNow;

                var result = await _gbccService.ExecuteHandoverAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        handoverId = result.HandoverId,
                        message = "GBCC handover activated successfully",
                        verification = result.VerificationSummary,
                        systemControl = new
                        {
                            opsController = result.SystemControlConfig.OpsController,
                            opsAuthority = result.SystemControlConfig.OpsAuthority,
                            opsMailbox = result.SystemControlConfig.OpsMailbox,
                            controlMode = result.SystemControlConfig.ControlMode.ToString()
                        },
                        activeSentinelRules = result.ActiveSentinelRules,
                        fallbackStatus = result.FallbackConfig.Enabled ? "ARMED" : "DISABLED",
                        opsMailboxStatus = result.OpsMailboxConfig.IsAuthoritative ? "ACTIVE" : "INACTIVE",
                        ackIngressStatus = result.ACKIngressConfig.EnforceDomainWhitelist ? "HARDENED" : "RELAXED",
                        timestamp = DateTime.UtcNow.ToString("O"),
                        duration = result.Duration.ToString(),
                        lickSignature = result.LickSignature
                    });
                }

                return BadRequest(new
                {
                    success = false,
                    handoverId = result.HandoverId,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Revoke Handover.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("handover/revoke")]
        public async Task<IActionResult> RevokeHandover(
            [FromBody] GBCCRevokeRequest request,
            CancellationToken ct)
        {
            try
            {
                if (string.IsNullOrEmpty(request.RequestedBy))
                {
                    request.RequestedBy = User.Identity?.Name ?? "system";
                }

                request.RequestId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                request.RequestedAt = DateTime.UtcNow;

                var result = await _gbccService.RevokeHandoverAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        revokeId = result.RevokeId,
                        message = "GBCC handover revoked successfully",
                        previousState = result.PreviousState,
                        currentState = result.CurrentState,
                        revokedAt = result.RevokedAt.ToString("O"),
                        revokedBy = result.RevokedBy,
                        reason = result.Reason,
                        lickSignature = result.LickSignature
                    });
                }

                return BadRequest(new
                {
                    success = false,
                    revokeId = result.RevokeId,
                    errors = result.Errors
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Status.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public async Task<IActionResult> GetStatus(CancellationToken ct)
        {
            try
            {
                var verification = await _gbccService.GetVerificationSummaryAsync(ct);
                var systemControl = await _gbccService.GetSystemControlConfigAsync(ct);
                var sentinelRules = await _gbccService.GetActiveSentinelRulesAsync(ct);

                return Ok(new
                {
                    success = true,
                    opsController = verification.OpsController,
                    opsAuthority = verification.OpsAuthority,
                    controlMode = verification.ControlMode.ToString(),
                    activeSentinelRules = verification.ActiveSentinelRules,
                    fallbackStatus = verification.FallbackStatus,
                    opsMailboxStatus = verification.OpsMailboxStatus,
                    ackIngressStatus = verification.ACKIngressStatus,
                    allSystemsOperational = verification.AllSystemsOperational,
                    timestamp = verification.TimestampUTC.ToString("O"),
                    lickSignature = verification.LickSignature
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Verification Summary.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("verification")]
        public async Task<IActionResult> GetVerificationSummary(CancellationToken ct)
        {
            try
            {
                var summary = await _gbccService.GetVerificationSummaryAsync(ct);

                return Ok(new
                {
                    success = true,
                    verification = summary
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Issue Execution Demand.
        /// </summary>
        /// <param name="demand">The demand parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("demand/issue")]
        public async Task<IActionResult> IssueExecutionDemand(
            [FromBody] ExecutionDemand demand,
            CancellationToken ct)
        {
            try
            {
                var result = await _gbccService.IssueExecutionDemandAsync(demand, ct);

                return Ok(new
                {
                    success = true,
                    demandId = result.DemandId,
                    transactionRef = result.TransactionRef,
                    uetr = result.UETR,
                    state = result.State.ToString(),
                    slaDeadline = result.SLADeadline?.ToString("O"),
                    issuedUnderAuthority = result.IssuedUnderAuthority,
                    lickSignature = result.LickSignature
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Process Bank ACK.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ack/process")]
        public async Task<IActionResult> ProcessBankACK(
            [FromBody] BankACKProcessRequest request,
            CancellationToken ct)
        {
            try
            {
                var result = await _gbccService.ProcessBankACKAsync(
                    request.RawMessage,
                    request.SenderDomain,
                    request.SPFPass,
                    request.DKIMPass,
                    request.DMARCPass,
                    ct);

                return Ok(new
                {
                    success = result.ValidationResult == ACKValidationResult.VALID,
                    messageId = result.MessageId,
                    validationResult = result.ValidationResult.ToString(),
                    demandId = result.DemandId,
                    transactionRef = result.TransactionRef,
                    state = result.State,
                    bankTicketRef = result.BankTicketRef,
                    receivedAt = result.ReceivedAt.ToString("O")
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Check SLA Breach.
        /// </summary>
        /// <param name="demandId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("sla/check/{demandId}")]
        public async Task<IActionResult> CheckSLABreach(string demandId, CancellationToken ct)
        {
            try
            {
                var isBreached = await _gbccService.CheckSLABreachAsync(demandId, ct);

                return Ok(new
                {
                    success = true,
                    demandId,
                    isBreached,
                    checkedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Execute Fallback.
        /// </summary>
        /// <param name="demandId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("fallback/execute/{demandId}")]
        public async Task<IActionResult> ExecuteFallback(string demandId, CancellationToken ct)
        {
            try
            {
                var executed = await _gbccService.ExecuteFallbackAsync(demandId, ct);

                return Ok(new
                {
                    success = executed,
                    demandId,
                    fallbackExecuted = executed,
                    executedAt = executed ? DateTime.UtcNow.ToString("O") : null,
                    message = executed
                        ? "Fallback executed successfully - Manual credit posted"
                        : "Fallback not executed - conditions not met"
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Daily Report.
        /// </summary>
        /// <param name="reportDate">The date value.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("report/daily")]
        public async Task<IActionResult> GetDailyReport(
            [FromQuery] DateTime? reportDate,
            CancellationToken ct)
        {
            try
            {
                var date = reportDate ?? DateTime.UtcNow.Date;
                var report = await _gbccService.GenerateDailyReportAsync(date, ct);

                return Ok(new
                {
                    success = true,
                    report
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Active Sentinel Rules.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("sentinel-rules")]
        public async Task<IActionResult> GetActiveSentinelRules(CancellationToken ct)
        {
            try
            {
                var rules = await _gbccService.GetActiveSentinelRulesAsync(ct);

                return Ok(new
                {
                    success = true,
                    ruleCount = rules.Count,
                    rules
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get System Control Config.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("system-control")]
        public async Task<IActionResult> GetSystemControlConfig(CancellationToken ct)
        {
            try
            {
                var config = await _gbccService.GetSystemControlConfigAsync(ct);

                return Ok(new
                {
                    success = true,
                    config
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GBCC-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GBCC", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GBCC",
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
                service = "GBCC",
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
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "GBCC", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class BankACKProcessRequest
    {
        public string RawMessage { get; set; } = string.Empty;
        public string SenderDomain { get; set; } = string.Empty;
        public bool SPFPass { get; set; }
        public bool DKIMPass { get; set; }
        public bool DMARCPass { get; set; }
    }
}
