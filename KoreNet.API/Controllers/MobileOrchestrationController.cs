using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers;

/// <summary>
/// </summary>
[ApiController]
[Route("api/mobile/orchestration")]
[Authorize]
public class MobileOrchestrationController : ControllerBase
{
    private readonly ILogger<MobileOrchestrationController> _logger;
private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly IUnifiedMobileOrchestrationService _orchestrationService;
    private readonly IAuditTrail _auditTrail;

    public MobileOrchestrationController(
        IUnifiedMobileOrchestrationService orchestrationService,
        IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _orchestrationService = orchestrationService;
        _auditTrail = auditTrail;
    }
    /// <summary>
    /// </summary>
    [HttpPost("payment/e2e")]
    public async Task<IActionResult> ExecuteE2EPayment(
        [FromBody] MobileE2EPaymentRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.E2EPayment.Request", new
        {
            koreId = request.KoreId,
            amount = request.Amount,
            currency = request.Currency,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteE2EPaymentAsync(request, ct);

        return Ok(response);
    }
    /// <summary>
    /// </summary>
    [HttpPost("escrow/lock")]
    public async Task<IActionResult> LockEscrow(
        [FromBody] MobileEscrowRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.Escrow.Lock", new
        {
            koreId = request.KoreId,
            amount = request.Amount,
            blockchain = request.Blockchain,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteEscrowLockAsync(request, ct);

        return Ok(response);
    }
    /// <summary>
    /// </summary>
    [HttpPost("escrow/release")]
    public async Task<IActionResult> ReleaseEscrow(
        [FromBody] MobileEscrowRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.Escrow.Release", new
        {
            koreId = request.KoreId,
            contractAddress = request.ContractAddress,
            blockchain = request.Blockchain,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteEscrowReleaseAsync(request, ct);

        return Ok(response);
    }
    /// <summary>
    /// </summary>
    [HttpPost("kip/resync")]
    public async Task<IActionResult> ExecuteKIPResync(
        [FromBody] MobileKIPResyncRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.KIP.Resync", new
        {
            koreId = request.KoreId,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteKIPResyncAsync(request, ct);

        return Ok(response);
    }
    /// <summary>
    /// </summary>
    [HttpPost("blockchain/transfer")]
    public async Task<IActionResult> ExecuteBlockchainTransfer(
        [FromBody] MobileBlockchainTransferRequest request,
        CancellationToken ct = default)
    {
        await _auditTrail.LogAsync("MobileOrchestration.Blockchain.Transfer", new
        {
            blockchain = request.Blockchain,
            amount = request.Amount,
            fromAddress = request.FromAddress,
            toAddress = request.ToAddress,
            timestamp = System.DateTime.UtcNow
        });

        var response = await _orchestrationService.ExecuteBlockchainTransferAsync(request, ct);

        return Ok(response);
    }
    /// <summary>
    /// </summary>
    [HttpGet("status/{orchestrationId}")]
    public async Task<IActionResult> GetOrchestrationStatus(
        string orchestrationId,
        CancellationToken ct = default)
    {
        var response = await _orchestrationService.GetOrchestrationStatusAsync(orchestrationId, ct);

        return Ok(response);
    }
    /// <summary>
    /// </summary>
    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealth(CancellationToken ct = default)
    {
        var response = await _orchestrationService.GetHealthAsync(ct);

        return Ok(response);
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
    public IActionResult Metrics() => Ok(new { service = "MobileOrchestration", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "MobileOrchestration-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("MobileOrchestration", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "MobileOrchestration",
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
                service = "MobileOrchestration",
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
=======
    [HttpPost("cross-integration/sync")]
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
=======
    [HttpPost("orchestrator/execute")]
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}
