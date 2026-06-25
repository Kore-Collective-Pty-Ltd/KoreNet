using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers;

/// <summary>
/// Kraken Exchange Integration Controller
/// Version: 7.7.7 - Production Grade
///
/// Full Kraken exchange integration: spot orders, withdrawals, balances,
/// price/ticker feeds, LICK authentication, UV visibility, GFO,
/// cross-integration sync, and orchestrator endpoints.
/// Route: /api/v1/exchange/kraken
/// </summary>
[ApiController]
[Route("api/v1/exchange/kraken")]
[Authorize]
public class KrakenController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<KrakenController> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKrakenService _krakenService;
    private readonly IKoreIdService _koreIdService;

    public KrakenController(
        ILogger<KrakenController> logger,
        IAuditTrail auditTrail,
        IKrakenService krakenService,
        IKoreIdService koreIdService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _auditTrail = auditTrail;
        _krakenService = krakenService;
        _koreIdService = koreIdService;
    }

    // ──────────── Market Data ────────────
    /// <summary>Get ticker for a trading pair.</summary>
    [HttpGet("ticker/{pair}")]
    [AllowAnonymous]
    public async Task<IActionResult> GetTicker(string pair)
    {
        try
        {
            var result = await _krakenService.GetTickerAsync(pair);
            return Ok(new { success = true, pair = result.Pair, last = result.LastPrice, bid = result.BidPrice, ask = result.AskPrice, exchange = "kraken", timestamp = result.RetrievedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Kraken ticker fetch failed for {Pair}", pair);
            throw;
        }
    }

    // ──────────── Account ────────────
    /// <summary>Get Kraken account balances.</summary>
    [HttpGet("balance")]
    public async Task<IActionResult> GetBalance()
    {
        try
        {
            var result = await _krakenService.GetBalanceAsync();
            return Ok(new { success = true, balances = result.Balances, exchange = "kraken", timestamp = result.RetrievedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Kraken balance fetch failed");
            throw;
        }
    }

    // ──────────── Trading ────────────
    /// <summary>Place an order on Kraken.</summary>
    [HttpPost("order")]
    public async Task<IActionResult> PlaceOrder([FromBody] KrakenOrderRequest request)
    {
        try
        {
            _logger.LogInformation("Kraken order: {Pair} {Type} {Volume}", request.Pair, request.Type, request.Volume);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _krakenService.PlaceOrderAsync(request.Pair, request.Type, request.OrderType, request.Volume, request.Price);
            return Ok(new { success = true, koreId, txId = result.TxId, pair = result.Pair, type = result.Type, status = result.Status, exchange = "kraken", timestamp = result.CreatedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Kraken order failed");
            throw;
        }
    }
    /// <summary>Withdraw crypto from Kraken to a pre-approved withdrawal key/address.</summary>
    [HttpPost("withdraw")]
    public async Task<IActionResult> Withdraw([FromBody] KrakenWithdrawalRequest request)
    {
        try
        {
            _logger.LogInformation("Kraken withdrawal: {Amount} {Asset} to key {Key}", request.Amount, request.Asset, request.Key);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _krakenService.WithdrawAsync(request.Asset, request.Key, request.Amount);
            return Ok(new { success = true, koreId, txId = result.TxId, asset = result.Pair, status = result.Status, exchange = "kraken", timestamp = result.CreatedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Kraken withdrawal failed");
            throw;
        }
    }
    /// <summary>Get status of a Kraken order by transaction ID.</summary>
    [HttpGet("order/{txId}/status")]
    public async Task<IActionResult> GetOrderStatus(string txId)
    {
        try
        {
            var status = await _krakenService.GetOrderStatusAsync(txId);
            return Ok(new { success = true, txId, status, exchange = "kraken", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Kraken order status failed for {TxId}", txId);
            throw;
        }
    }

    // ──────────── Standard KoreNet endpoints ────────────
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
    public IActionResult Metrics() => Ok(new { service = "Kraken", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Kraken-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Kraken", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Kraken",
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
                service = "Kraken",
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
}

// ──────────── Request models ────────────

public class KrakenOrderRequest
{
    public string Pair { get; set; } = string.Empty;
    public string Type { get; set; } = "buy";
    public string OrderType { get; set; } = "market";
    public decimal Volume { get; set; }
    public decimal? Price { get; set; }
}

public class KrakenWithdrawalRequest
{
    public string Asset { get; set; } = string.Empty;
    public string Key { get; set; } = string.Empty;
    public decimal Amount { get; set; }
}
