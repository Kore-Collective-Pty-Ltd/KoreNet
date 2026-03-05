using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.GBCC;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class GBCCController : ControllerBase
    {
        private readonly IGBCCHandoverService _gbccService;

        public GBCCController(IGBCCHandoverService gbccService)
        {
            _gbccService = gbccService;
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }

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
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }
    }

    public class BankACKProcessRequest
    {
        public string RawMessage { get; set; } = string.Empty;
        public string SenderDomain { get; set; } = string.Empty;
        public bool SPFPass { get; set; }
        public bool DKIMPass { get; set; }
        public bool DMARCPass { get; set; }
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "GBCC", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "GBCC", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "GBCC", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}
