using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System;
using System.Linq;
using System.Threading.Tasks;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class AtomicSwapController : ControllerBase
        {
        private readonly ILogger<AtomicSwapController> _logger;
    private readonly IBlockchainAtomicSwapService _swapService;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        public AtomicSwapController(
        ILogger<AtomicSwapController> logger,
        IBlockchainAtomicSwapService swapService,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _logger = logger;
        _swapService = swapService ?? throw new ArgumentNullException(nameof(swapService));
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        }
        /// <summary>
        /// Initiate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initiate")]
        public async Task<IActionResult> Initiate([FromBody] SwapInitiateRequest request, CancellationToken ct)
        {
            if (request.OfferAmount <= 0 || string.IsNullOrWhiteSpace(request.OfferAsset) || string.IsNullOrWhiteSpace(request.WantAsset))
                return BadRequest(new { success = false, error = "offerAmount, offerAsset, and wantAsset are required" });
            var result = await _swapService.ExecuteSwapAsync(new AtomicSwapRequest
            {
                GiveAsset = request.OfferAsset,
                GiveAmount = (double)request.OfferAmount,
                ReceiveAsset = request.WantAsset,
                FromAddress = request.Counterparty,
                CorrelationId = HttpContext.TraceIdentifier
            }, ct);
            if (!result.Success || string.IsNullOrWhiteSpace(result.TransactionHash))
                return StatusCode(StatusCodes.Status502BadGateway, new { success = false, result.SwapId, result.Status, result.Error });
            return Ok(new { success = true, result.SwapId, result.Status, transactionHash = result.TransactionHash, result.Details });
        }
        /// <summary>
        /// Accept.
        /// </summary>
        /// <param name="swapId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{swapId}/accept")]
        public IActionResult Accept(string swapId) => Conflict(new { success = false, swapId, error = "Atomic swaps execute as one governed operation; no separate accept state is persisted." });
        /// <summary>
        /// Claim.
        /// </summary>
        /// <param name="swapId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{swapId}/claim")]
        public IActionResult Claim(string swapId, [FromBody] SwapClaimRequest request) => Conflict(new { success = false, swapId, error = "No persisted HTLC claim provider is registered for this API." });
        /// <summary>
        /// Refund.
        /// </summary>
        /// <param name="swapId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{swapId}/refund")]
        public IActionResult Refund(string swapId) => Conflict(new { success = false, swapId, error = "No persisted HTLC refund provider is registered for this API." });
        /// <summary>
        /// Get Swap.
        /// </summary>
        /// <param name="swapId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{swapId}")]
        public async Task<IActionResult> GetSwap(string swapId, CancellationToken ct)
        {
            var swap = await _swapService.GetSwapAsync(swapId, ct);
            if (swap == null)
                return NotFound(new { success = false, swapId, error = "No atomic swap recorded with this id." });

            return Ok(new
            {
                success = swap.Success,
                swap.SwapId,
                swap.Status,
                transactionHash = swap.TransactionHash,
                swap.Error,
                swap.Details,
                swap.CreatedAtUtc,
                swap.CompletedAtUtc
            });
        }
        /// <summary>
        /// List Active.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("active")]
        public async Task<IActionResult> ListActive([FromQuery] int limit = 50, CancellationToken ct = default)
        {
            var swaps = await _swapService.ListActiveAsync(limit, ct);
            return Ok(new
            {
                success = true,
                count = swaps.Count,
                definition = "EXECUTING",
                swaps = swaps.Select(s => new
                {
                    s.SwapId,
                    s.Status,
                    transactionHash = s.TransactionHash,
                    s.Error,
                    s.CreatedAtUtc,
                    s.CompletedAtUtc
                })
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
        public IActionResult Metrics() => KoreNet.API.Helpers.LiveHealthResponses.Metrics(this, "AtomicSwap");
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "AtomicSwap-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("AtomicSwap", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "AtomicSwap",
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
                service = "AtomicSwap",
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
    public class SwapInitiateRequest { public string Initiator { get; set; } = string.Empty; public string Counterparty { get; set; } = string.Empty; public string OfferAsset { get; set; } = string.Empty; public decimal OfferAmount { get; set; } public string WantAsset { get; set; } = string.Empty; public decimal WantAmount { get; set; } }
    public class SwapClaimRequest { public string Secret { get; set; } = string.Empty; }
}
