using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System;
using System.Threading.Tasks;
using System.Threading;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/global-clearing-resolution")]
    [Authorize]
    public partial class GlobalClearingResolutionController : ControllerBase
        {
            private readonly ILogger<GlobalClearingResolutionController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IGlobalClearingResolutionOrchestrator _globalOrchestrator;
        private readonly IAuditTrail _auditTrail;

        public GlobalClearingResolutionController(
            IGlobalClearingResolutionOrchestrator globalOrchestrator,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _globalOrchestrator = globalOrchestrator;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Execute Global Clearing Resolution.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute")]
        [ProducesResponseType(typeof(GlobalClearingResolutionResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ExecuteGlobalClearingResolution(
            [FromBody] GlobalClearingResolutionApiRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.ExecuteRequested", new
                {
                    request.Priority,
                    request.TargetJurisdictions,
                    request.ExecuteGFOProtocol,
                    request.SyncAllLedgers,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var serviceRequest = new GlobalClearingResolutionRequest
                {
                    RequestedBy = userId,
                    Priority = request.Priority ?? "HIGH",
                    TargetJurisdictions = request.TargetJurisdictions,
                    MaxTransactionAgeHours = request.MaxTransactionAgeHours,
                    AutoEscalateOnSlaBreak = request.AutoEscalateOnSlaBreak ?? true,
                    ExecuteGFOProtocol = request.ExecuteGFOProtocol ?? true,
                    SyncAllLedgers = request.SyncAllLedgers ?? true,
                    BroadcastToULL = request.BroadcastToULL ?? true
                };

                var result = await _globalOrchestrator.ExecuteGlobalClearingResolutionAsync(serviceRequest, ct);

                if (!result.Success)
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "GLOBAL_RESOLUTION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to execute global clearing resolution"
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
        /// Get Global Visibility Report.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("visibility-report")]
        [ProducesResponseType(typeof(GlobalClearingVisibilityReport), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> GetGlobalVisibilityReport(
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.VisibilityReportRequested", new
                {
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var result = await _globalOrchestrator.GetGlobalVisibilityReportAsync(ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Sync All Ledgers.
        /// </summary>
        /// <param name="resolutionId">The unique identifier.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sync-ledgers/{resolutionId}")]
        [ProducesResponseType(typeof(GlobalLedgerSyncResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> SyncAllLedgers(
            string resolutionId,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.SyncLedgersRequested", new
                {
                    resolutionId,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(resolutionId))
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Resolution ID is required"
                    });
                }

                var result = await _globalOrchestrator.SyncAllLedgersAsync(resolutionId, ct);

                if (!result.Success)
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "LEDGER_SYNC_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to sync ledgers"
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
        /// Broadcast To All ULL Targets.
        /// </summary>
        /// <param name="resolutionId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("broadcast-ull/{resolutionId}")]
        [ProducesResponseType(typeof(GlobalULLBroadcastResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> BroadcastToAllULLTargets(
            string resolutionId,
            [FromBody] ULLBroadcastApiRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.ULLBroadcastRequested", new
                {
                    resolutionId,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(resolutionId))
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Resolution ID is required"
                    });
                }

                var dummyResult = new GlobalClearingResolutionResult
                {
                    GlobalResolutionId = resolutionId,
                    Status = "BROADCAST_REQUESTED"
                };

                var result = await _globalOrchestrator.BroadcastToAllULLTargetsAsync(resolutionId, dummyResult, ct);

                if (!result.Success)
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "ULL_BROADCAST_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to broadcast to ULL targets"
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
        /// Execute GFO Protocol.
        /// </summary>
        /// <param name="resolutionId">The unique identifier.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute-gfo/{resolutionId}")]
        [ProducesResponseType(typeof(GFOExecutionResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 400)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ExecuteGFOProtocol(
            string resolutionId,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.GFOProtocolRequested", new
                {
                    resolutionId,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(resolutionId))
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Resolution ID is required"
                    });
                }

                var result = await _globalOrchestrator.ExecuteGFOProtocolAsync(resolutionId, ct);

                if (!result.Success)
                {
                    return BadRequest(new GlobalClearingResolutionErrorResponse
                    {
                        Success = false,
                        ErrorCode = "GFO_PROTOCOL_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to execute GFO protocol"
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
        /// Get Global Metrics.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [ProducesResponseType(typeof(GlobalClearingMetrics), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> GetGlobalMetrics(
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("GlobalClearingResolution.MetricsRequested", new
                {
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var result = await _globalOrchestrator.GetGlobalMetricsAsync(ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Execute Auto Global Resolution.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute-auto")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(GlobalClearingResolutionResult), 200)]
        [ProducesResponseType(typeof(GlobalClearingResolutionErrorResponse), 500)]
        public async Task<IActionResult> ExecuteAutoGlobalResolution(
            CancellationToken ct = default)
        {
            try
            {
                await _auditTrail.LogAsync("GlobalClearingResolution.AutoExecuteRequested", new
                {
                    requestedBy = "SYSTEM_AUTO",
                    timestamp = DateTime.UtcNow
                });

                var serviceRequest = new GlobalClearingResolutionRequest
                {
                    RequestedBy = "SYSTEM_AUTO",
                    Priority = "HIGH",
                    MaxTransactionAgeHours = 72,
                    AutoEscalateOnSlaBreak = true,
                    ExecuteGFOProtocol = true,
                    SyncAllLedgers = true,
                    BroadcastToULL = true
                };

                var result = await _globalOrchestrator.ExecuteGlobalClearingResolutionAsync(serviceRequest, ct);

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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GlobalClearingResolution-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GlobalClearingResolution", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GlobalClearingResolution",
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
                service = "GlobalClearingResolution",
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

}

    public class GlobalClearingResolutionErrorResponse
    {
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class GlobalClearingResolutionApiRequest
    {
        public string? Priority { get; set; }
        public string[]? TargetJurisdictions { get; set; }
        public int? MaxTransactionAgeHours { get; set; }
        public bool? AutoEscalateOnSlaBreak { get; set; }
        public bool? ExecuteGFOProtocol { get; set; }
        public bool? SyncAllLedgers { get; set; }
        public bool? BroadcastToULL { get; set; }
    }

    public class ULLBroadcastApiRequest
    {
        public string[]? TargetSystems { get; set; }
        public bool? IncludeMetrics { get; set; }
    }
}
