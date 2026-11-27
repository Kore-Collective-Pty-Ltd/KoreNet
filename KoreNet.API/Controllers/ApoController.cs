using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/apo")]
    [Authorize]
    public partial class ApoController : ControllerBase
    {
        private readonly ILogger<ApoController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly global::Common.Fabric.Services.IAPOVisibilityPipelineService _apoPipeline;

        // W25: wired to the real Common.Fabric APOVisibilityPipelineService
        // (registered by AddCommonFabric) — the authoritative APO state
        // machine (VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE) with
        // transition validation and audit trail.
        public ApoController(ILogger<ApoController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            global::Common.Fabric.Services.IAPOVisibilityPipelineService apoPipeline)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;
        _apoPipeline = apoPipeline;

            _logger = logger;
        }
        /// <summary>
        /// Finalize.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("finalize")]
        public async Task<IActionResult> Finalize([FromBody] ApoFinalizeRequest request)
        {
            // W25: real APO state transition via the pipeline service. The
            // service enforces valid ±1 state transitions and audits every
            // change; an illegal jump is rejected, never fabricated.
            if (string.IsNullOrWhiteSpace(request.TransferId))
            {
                return BadRequest(new { success = false, error = "transferId is required" });
            }
            if (!Enum.TryParse<global::Common.Fabric.Services.APOState>(
                    request.TargetState, ignoreCase: true, out var targetState))
            {
                return BadRequest(new
                {
                    success = false,
                    error = $"Unknown APO target state '{request.TargetState}'. Valid: VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE"
                });
            }
            var authorizedBy = !string.IsNullOrWhiteSpace(request.KoreId)
                ? request.KoreId
                : (User?.Identity?.Name ?? "unknown");
            var transitioned = await _apoPipeline.TransitionStateAsync(
                request.TransferId, targetState, authorizedBy);
            if (!transitioned)
            {
                var current = await _apoPipeline.GetVisibilityStateAsync(request.TransferId);
                return Conflict(new
                {
                    success = false,
                    status = "INVALID_TRANSITION",
                    transferId = request.TransferId,
                    currentState = current.CurrentState.ToString(),
                    requestedState = targetState.ToString(),
                    error = "APO state machine rejected the transition (only adjacent-state moves are permitted)",
                    processor = "APOVisibilityPipelineService",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            var state = await _apoPipeline.GetVisibilityStateAsync(request.TransferId);
            return Ok(new
            {
                success = true,
                status = "TRANSITIONED",
                transferId = request.TransferId,
                currentState = state.CurrentState.ToString(),
                stateChangedAt = state.StateChangedAt,
                authorizedBy = state.AuthorizedBy,
                traceId = state.TraceId,
                processor = "APOVisibilityPipelineService",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Status.
        /// </summary>
        /// <param name="transferId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status/{transferId}")]
        public async Task<IActionResult> GetStatus(string transferId)
        {
            // W25: real APO state lookup via the pipeline service (in-memory
            // authoritative state + transition history, audit-logged).
            var state = await _apoPipeline.GetVisibilityStateAsync(transferId);
            var history = await _apoPipeline.GetStateHistoryAsync(transferId);
            return Ok(new
            {
                success = true,
                status = "OK",
                transferId,
                apoState = state.CurrentState.ToString(),
                stateChangedAt = state.StateChangedAt,
                authorizedBy = state.AuthorizedBy,
                traceId = state.TraceId,
                transitionCount = history.Count,
                transitions = history.Select(h => new
                {
                    fromState = h.FromState.ToString(),
                    toState = h.ToState.ToString(),
                    transitionedAt = h.TransitionedAt,
                    authorizedBy = h.AuthorizedBy
                }),
                processor = "APOVisibilityPipelineService",
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
                service = "Apo",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Apo-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Apo", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Apo",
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Apo",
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
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}

    public class ApoFinalizeRequest
    {
        public string TransferId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string? TargetState { get; set; } = "SPENDABLE";
        public string AnchorHash { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public bool AutoApproval { get; set; }
    
    }
}
