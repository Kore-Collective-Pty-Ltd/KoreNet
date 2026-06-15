using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Threading;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/clearing-resolution")]
    [Authorize]
    public partial class ClearingResolutionController : ControllerBase
        {
            private readonly ILogger<ClearingResolutionController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IClearingResolutionService _clearingResolutionService;
        private readonly IAuditTrail _auditTrail;

        public ClearingResolutionController(
            IClearingResolutionService clearingResolutionService,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _clearingResolutionService = clearingResolutionService;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Execute Last Mile Clearing Resolution.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute")]
        [ProducesResponseType(typeof(ClearingResolutionResult), 200)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ExecuteLastMileClearingResolution(
            [FromBody] ClearingResolutionApiRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("ClearingResolution.ExecuteRequested", new
                {
                    request.Priority,
                    request.MaxTransactionAgeHours,
                    request.AutoEscalateOnSlaBreak,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var serviceRequest = new ClearingResolutionRequest
                {
                    RequestedBy = userId,
                    Priority = request.Priority ?? "HIGH",
                    MaxTransactionAgeHours = request.MaxTransactionAgeHours,
                    AutoEscalateOnSlaBreak = request.AutoEscalateOnSlaBreak ?? true,
                    SpecificTransactionReferences = request.SpecificTransactionReferences
                };

                var result = await _clearingResolutionService.ExecuteLastMileClearingResolutionAsync(serviceRequest, ct);

                if (!result.Success)
                {
                    return BadRequest(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "RESOLUTION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to execute clearing resolution"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Identify Stuck Transactions.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("identify-stuck")]
        [ProducesResponseType(typeof(List<StuckTransactionRecord>), 200)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> IdentifyStuckTransactions(
            [FromBody] StuckTransactionQueryRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("ClearingResolution.IdentifyStuckRequested", new
                {
                    request.LedgerStatuses,
                    request.MaxAgeHours,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var query = new StuckTransactionQuery
                {
                    LedgerStatuses = request.LedgerStatuses ?? new[] { "POSTED", "RELEASED" },
                    ExcludeCredited = request.ExcludeCredited ?? true,
                    ExcludeValueDateConfirmed = request.ExcludeValueDateConfirmed ?? true,
                    MaxAgeHours = request.MaxAgeHours ?? 72
                };

                var result = await _clearingResolutionService.IdentifyStuckTransactionsAsync(query, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Classify Delay Cause.
        /// </summary>
        /// <param name="transactionReference">The transactionReference parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("classify-delay/{transactionReference}")]
        [ProducesResponseType(typeof(DelayCauseClassification), 200)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ClassifyDelayCause(
            string transactionReference,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("ClearingResolution.ClassifyDelayRequested", new
                {
                    transactionReference,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(transactionReference))
                {
                    return BadRequest(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Transaction reference is required"
                    });
                }

                var result = await _clearingResolutionService.ClassifyDelayCauseAsync(transactionReference, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Generate Ops Resolution Instruction.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("generate-ops-instruction")]
        [ProducesResponseType(typeof(OpsResolutionInstructionResult), 200)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> GenerateOpsResolutionInstruction(
            [FromBody] OpsResolutionInstructionApiRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("ClearingResolution.GenerateOpsInstructionRequested", new
                {
                    request.TransactionReference,
                    request.ReceivingBank,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.TransactionReference))
                {
                    return BadRequest(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Transaction reference is required"
                    });
                }

                var serviceRequest = new OpsResolutionInstructionRequest
                {
                    TransactionReference = request.TransactionReference,
                    LedgerId = request.LedgerId ?? string.Empty,
                    ReceivingBank = request.ReceivingBank ?? string.Empty,
                    ReceivingBankSwift = request.ReceivingBankSwift ?? string.Empty,
                    NostroVostroIndicator = request.NostroVostroIndicator ?? string.Empty,
                    Amount = request.Amount ?? 0,
                    Currency = request.Currency ?? string.Empty,
                    UETR = request.UETR ?? string.Empty,
                    KoreId = request.KoreId ?? string.Empty,
                    DelayCause = request.DelayCause ?? string.Empty
                };

                var result = await _clearingResolutionService.GenerateOpsResolutionInstructionAsync(serviceRequest, ct);

                if (!result.Success)
                {
                    return BadRequest(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INSTRUCTION_GENERATION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to generate ops resolution instruction"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Escalate Transaction.
        /// </summary>
        /// <param name="transactionReference">The transactionReference parameter.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/{transactionReference}")]
        [ProducesResponseType(typeof(EscalationResult), 200)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> EscalateTransaction(
            string transactionReference,
            [FromBody] EscalationApiRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("ClearingResolution.EscalateRequested", new
                {
                    transactionReference,
                    request.EscalationReason,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(transactionReference))
                {
                    return BadRequest(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Transaction reference is required"
                    });
                }

                var result = await _clearingResolutionService.EscalateTransactionAsync(
                    transactionReference,
                    request.EscalationReason ?? "Manual escalation - SLA breach",
                    ct);

                if (!result.Success)
                {
                    return BadRequest(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "ESCALATION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to escalate transaction"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Confirm Credit And Close.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("confirm-credit")]
        [ProducesResponseType(typeof(CreditConfirmationResult), 200)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ConfirmCreditAndClose(
            [FromBody] CreditConfirmationApiRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("ClearingResolution.ConfirmCreditRequested", new
                {
                    request.TransactionReference,
                    request.HasCreditAdvice,
                    request.HasValueDateConfirmation,
                    request.HasBalanceAvailabilitySignal,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.TransactionReference))
                {
                    return BadRequest(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Transaction reference is required"
                    });
                }

                var serviceRequest = new CreditConfirmationRequest
                {
                    TransactionReference = request.TransactionReference,
                    HasCreditAdvice = request.HasCreditAdvice ?? false,
                    HasValueDateConfirmation = request.HasValueDateConfirmation ?? false,
                    HasBalanceAvailabilitySignal = request.HasBalanceAvailabilitySignal ?? false,
                    CreditAdviceReference = request.CreditAdviceReference,
                    ValueDateConfirmationReference = request.ValueDateConfirmationReference
                };

                var result = await _clearingResolutionService.ConfirmCreditAndCloseAsync(serviceRequest, ct);

                if (!result.Success)
                {
                    return BadRequest(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "CONFIRMATION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to confirm credit"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Resolution Report.
        /// </summary>
        /// <param name="resolutionId">The unique identifier.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("report/{resolutionId}")]
        [ProducesResponseType(typeof(ClearingResolutionReport), 200)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 404)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> GetResolutionReport(
            string resolutionId,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("ClearingResolution.ReportRequested", new
                {
                    resolutionId,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(resolutionId))
                {
                    return BadRequest(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Resolution ID is required"
                    });
                }

                var result = await _clearingResolutionService.GenerateResolutionReportAsync(resolutionId, ct);

                if (!result.Success)
                {
                    return NotFound(new ClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "REPORT_GENERATION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to generate resolution report"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Endpoint: execute-auto.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute-auto")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(ClearingResolutionResult), 200)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(ClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ExecuteAutoResolution(
            CancellationToken ct = default)
        {
            try
            {
                await _auditTrail.LogAsync("ClearingResolution.AutoExecuteRequested", new
                {
                    requestedBy = "SYSTEM_AUTO",
                    timestamp = DateTime.UtcNow
                });

                var serviceRequest = new ClearingResolutionRequest
                {
                    RequestedBy = "SYSTEM_AUTO",
                    Priority = "HIGH",
                    MaxTransactionAgeHours = 72,
                    AutoEscalateOnSlaBreak = true
                };

                var result = await _clearingResolutionService.ExecuteLastMileClearingResolutionAsync(serviceRequest, ct);

                return Ok(result);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "ClearingResolution-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("ClearingResolution", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "ClearingResolution",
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
                service = "ClearingResolution",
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
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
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
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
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
        public IActionResult Metrics() => Ok(new { service = "ClearingResolution", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class ClearingResolutionErrorResponse
    {
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ClearingResolutionApiRequest
    {
        public string? Priority { get; set; }
        public int? MaxTransactionAgeHours { get; set; }
        public bool? AutoEscalateOnSlaBreak { get; set; }
        public List<string>? SpecificTransactionReferences { get; set; }
    }

    public class StuckTransactionQueryRequest
    {
        public string[]? LedgerStatuses { get; set; }
        public bool? ExcludeCredited { get; set; }
        public bool? ExcludeValueDateConfirmed { get; set; }
        public int? MaxAgeHours { get; set; }
    }

    public class OpsResolutionInstructionApiRequest
    {
        public string TransactionReference { get; set; } = string.Empty;
        public string? LedgerId { get; set; }
        public string? ReceivingBank { get; set; }
        public string? ReceivingBankSwift { get; set; }
        public string? NostroVostroIndicator { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? UETR { get; set; }
        public string? KoreId { get; set; }
        public string? DelayCause { get; set; }
    }

    public class EscalationApiRequest
    {
        public string? EscalationReason { get; set; }
    }

    public class CreditConfirmationApiRequest
    {
        public string TransactionReference { get; set; } = string.Empty;
        public bool? HasCreditAdvice { get; set; }
        public bool? HasValueDateConfirmation { get; set; }
        public bool? HasBalanceAvailabilitySignal { get; set; }
        public string? CreditAdviceReference { get; set; }
        public string? ValueDateConfirmationReference { get; set; }
    }
}
