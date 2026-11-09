using global::Common.Fabric.Services;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Threading;
using System;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class UllController : ControllerBase
    {
        private readonly ILogger<UllController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly IUllBroadcastOrchestrator _ullBroadcastOrchestrator;
        private readonly IM1SettlementStore _m1SettlementStore;

        public UllController(ILogger<UllController> logger, IUllBroadcastOrchestrator ullBroadcastOrchestrator,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            IM1SettlementStore m1SettlementStore)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _logger = logger;
            _ullBroadcastOrchestrator = ullBroadcastOrchestrator;
            _m1SettlementStore = m1SettlementStore;
        }

        private IActionResult ProductionEndpointUnavailable(string operation) =>
            KoreNet.API.Helpers.ProductionEndpointHelper.Resolve(this, operation);
        /// <summary>
        /// Broadcast.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("broadcast")]
        [AllowAnonymous]
        public async Task<IActionResult> Broadcast([FromBody] UllBroadcastRequest request, CancellationToken ct = default)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    request.KoreId = request.SettlementId ?? request.TransactionId;
                }
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    return BadRequest(new
                    {
                        success = false,
                        error = "KoreId is required"
                    });
                }

                if ((request.BroadcastSystems == null || request.BroadcastSystems.Count == 0)
                    && request.BroadcastTargets is { Count: > 0 })
                {
                    request.BroadcastSystems = request.BroadcastTargets;
                }

                _logger.LogInformation("Broadcasting to ULL: {KoreId}", request.KoreId);

                var result = await _ullBroadcastOrchestrator.BroadcastAsync(request, ct);

                if (!string.IsNullOrEmpty(request.TransactionId) || !string.IsNullOrEmpty(request.SettlementId))
                {
                    var leg = new M1SettlementLeg
                    {
                        SettlementId = request.SettlementId,
                        TransactionId = request.TransactionId,
                        LedgerId = request.LedgerId,
                        VaultId = request.VaultId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        LockId = request.LockId,
                        ClassificationId = request.ClassificationId,
                        BroadcastId = request.BroadcastId,
                        KoreId = request.KoreId,
                        Uetr = request.Uetr,
                        TxHash = result.TxHash,
                        StageStatus = "ULL_BROADCAST",
                        ApiOk = result.Success,
                        DetailJson = System.Text.Json.JsonSerializer.Serialize(request),
                    };
                    var persisted = await _m1SettlementStore.RecordUllBroadcastAsync(leg, ct);
                    if (!persisted.Persisted)
                    {
                        _logger.LogError("ULL broadcast SQL persistence failed: {Error}", persisted.Error);
                    }
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting to ULL");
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
                service = "Ull",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Ull-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Ull", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Ull",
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
                service = "Ull",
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
        {
            return ProductionEndpointUnavailable("gfo/execute");
        }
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
    public IActionResult CrossIntegrationSync([FromBody] object request)
    {
        return ProductionEndpointUnavailable("cross-integration/sync");
    }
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
    public IActionResult OrchestratorExecute([FromBody] object request)
    {
        return ProductionEndpointUnavailable("orchestrator/execute");
    }

}
}
