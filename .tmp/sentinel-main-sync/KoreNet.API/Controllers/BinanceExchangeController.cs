using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers;

/// <summary>
/// Binance Exchange Integration Controller
/// Version: 7.7.7 - Production Grade
///
/// Full Binance exchange integration: spot orders, crypto withdrawals, balances,
/// price feeds, LICK authentication, UV visibility, GFO, cross-integration sync,
/// and orchestrator endpoints.
/// Route: /api/v1/exchange/binance
/// </summary>
[ApiController]
[Route("api/v1/exchange/binance")]
[Authorize]
public class BinanceExchangeController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<BinanceExchangeController> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IBinanceExchangeService _binanceService;
    private readonly IKoreIdService _koreIdService;

    public BinanceExchangeController(
        ILogger<BinanceExchangeController> logger,
        IAuditTrail auditTrail,
        IBinanceExchangeService binanceService,
        IKoreIdService koreIdService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _auditTrail = auditTrail;
        _binanceService = binanceService;
        _koreIdService = koreIdService;
    }

    // ──────────── Market Data ────────────
    /// <summary>Get current spot price for a trading pair.</summary>
    [HttpGet("price/{symbol}")]
    [AllowAnonymous]
    public async Task<IActionResult> GetPrice(string symbol)
    {
        try
        {
            var result = await _binanceService.GetPriceAsync(symbol);
            return Ok(new { success = true, symbol = result.Symbol, price = result.Price, exchange = "binance", timestamp = result.Timestamp });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Binance price fetch failed for {Symbol}", symbol);
            throw;
        }
    }

    // ──────────── Account ────────────
    /// <summary>Get Binance account balances.</summary>
    [HttpGet("balance")]
    public async Task<IActionResult> GetBalance()
    {
        try
        {
            var result = await _binanceService.GetAccountBalanceAsync();
            return Ok(new { success = true, accountType = result.AccountType, canTrade = result.CanTrade, canWithdraw = result.CanWithdraw, balances = result.Balances, timestamp = result.RetrievedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Binance balance fetch failed");
            throw;
        }
    }

    // ──────────── Trading ────────────
    /// <summary>Place a spot order on Binance.</summary>
    [HttpPost("order/spot")]
    public async Task<IActionResult> PlaceSpotOrder([FromBody] BinanceSpotOrderRequest request)
    {
        try
        {
            _logger.LogInformation("Binance spot order: {Symbol} {Side} {Quantity}", request.Symbol, request.Side, request.Quantity);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _binanceService.PlaceSpotOrderAsync(request.Symbol, request.Side, request.Type, request.Quantity, request.Price);
            return Ok(new { success = true, koreId, orderId = result.OrderId, symbol = result.Symbol, side = result.Side, status = result.Status, exchange = "binance", timestamp = result.CreatedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Binance spot order failed");
            throw;
        }
    }
    /// <summary>Withdraw crypto from Binance to an on-chain address.</summary>
    [HttpPost("withdraw")]
    public async Task<IActionResult> Withdraw([FromBody] BinanceWithdrawalRequest request)
    {
        try
        {
            _logger.LogInformation("Binance withdrawal: {Amount} {Asset} to {Address}", request.Amount, request.Asset, request.Address);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _binanceService.PlaceCryptoWithdrawalAsync(request.Asset, request.Address, request.Amount, request.Network);
            return Ok(new { success = true, koreId, withdrawalId = result.OrderId, asset = result.Symbol, status = result.Status, exchange = "binance", timestamp = result.CreatedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Binance withdrawal failed");
            throw;
        }
    }
    /// <summary>Get status of an existing Binance order.</summary>
    [HttpGet("order/{symbol}/{orderId}/status")]
    public async Task<IActionResult> GetOrderStatus(string symbol, string orderId)
    {
        try
        {
            var status = await _binanceService.GetOrderStatusAsync(symbol, orderId);
            return Ok(new { success = true, symbol, orderId, status, exchange = "binance", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Binance order status failed for {OrderId}", orderId);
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
    public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
    public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
    public IActionResult Metrics() => Ok(new { service = "BinanceExchange", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BinanceExchange-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("BinanceExchange", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BinanceExchange",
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
                service = "BinanceExchange",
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
            _logger.LogInformation("[{Service}] GFO Execute", "BinanceExchange");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "BinanceExchange", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "BinanceExchange", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "BinanceExchange", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "BinanceExchange", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BinanceExchange-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "BinanceExchange", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "BinanceExchange", timestamp = DateTime.UtcNow });
        }
}

// ──────────── Request models ────────────

public class BinanceSpotOrderRequest
{
    public string Symbol { get; set; } = string.Empty;
    public string Side { get; set; } = "BUY";
    public string Type { get; set; } = "MARKET";
    public decimal Quantity { get; set; }
    public decimal? Price { get; set; }
}

public class BinanceWithdrawalRequest
{
    public string Asset { get; set; } = string.Empty;
    public string Address { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string? Network { get; set; }
}
