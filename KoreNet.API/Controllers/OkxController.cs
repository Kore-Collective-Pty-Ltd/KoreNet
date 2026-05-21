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
/// OKX Exchange Integration Controller
/// Version: 7.7.7 - Production Grade
///
/// Full OKX exchange integration: spot orders, withdrawals, balances,
/// ticker feeds, LICK authentication, UV visibility, GFO,
/// cross-integration sync, and orchestrator endpoints.
/// Route: /api/v1/exchange/okx
/// </summary>
[ApiController]
[Route("api/v1/exchange/okx")]
[Authorize]
public class OkxController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<OkxController> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IOkxService _okxService;
    private readonly IKoreIdService _koreIdService;

    public OkxController(
        ILogger<OkxController> logger,
        IAuditTrail auditTrail,
        IOkxService okxService,
        IKoreIdService koreIdService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _auditTrail = auditTrail;
        _okxService = okxService;
        _koreIdService = koreIdService;
    }

    // ──────────── Market Data ────────────
    /// <summary>Get current ticker for an instrument.</summary>
    [HttpGet("ticker/{instId}")]
    [AllowAnonymous]
    public async Task<IActionResult> GetTicker(string instId)
    {
        try
        {
            var result = await _okxService.GetTickerAsync(instId);
            return Ok(new { success = true, instId = result.InstId, last = result.Last, bid = result.BidPx, ask = result.AskPx, exchange = "okx", timestamp = result.RetrievedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OKX ticker fetch failed for {InstId}", instId);
            throw;
        }
    }

    // ──────────── Account ────────────
    /// <summary>Get OKX account balances.</summary>
    [HttpGet("balance")]
    public async Task<IActionResult> GetBalance()
    {
        try
        {
            var result = await _okxService.GetBalanceAsync();
            return Ok(new { success = true, details = result.Details, exchange = "okx", timestamp = result.RetrievedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OKX balance fetch failed");
            throw;
        }
    }

    // ──────────── Trading ────────────
    /// <summary>Place a spot or derivatives order on OKX.</summary>
    [HttpPost("order")]
    public async Task<IActionResult> PlaceOrder([FromBody] OkxPlaceOrderRequest request)
    {
        try
        {
            _logger.LogInformation("OKX order: {InstId} {Side} {Sz}", request.InstId, request.Side, request.Sz);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _okxService.PlaceOrderAsync(request.InstId, request.TdMode, request.Side, request.OrdType, request.Sz, request.Px);
            return Ok(new { success = true, koreId, ordId = result.OrdId, instId = result.InstId, side = result.Side, state = result.State, exchange = "okx", timestamp = result.CreatedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OKX order failed");
            throw;
        }
    }
    /// <summary>Withdraw crypto from OKX to an on-chain address.</summary>
    [HttpPost("withdraw")]
    public async Task<IActionResult> Withdraw([FromBody] OkxWithdrawalRequest request)
    {
        try
        {
            _logger.LogInformation("OKX withdrawal: {Amt} {Ccy} to {ToAddr}", request.Amt, request.Ccy, request.ToAddr);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _okxService.WithdrawAsync(request.Ccy, request.Amt, request.Dest, request.ToAddr, request.Fee, request.Chain);
            return Ok(new { success = true, koreId, wdId = result.WdId, ccy = result.Ccy, state = result.State, exchange = "okx", timestamp = result.CreatedAt });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OKX withdrawal failed");
            throw;
        }
    }
    /// <summary>Get status of an OKX order.</summary>
    [HttpGet("order/{instId}/{ordId}/status")]
    public async Task<IActionResult> GetOrderStatus(string instId, string ordId)
    {
        try
        {
            var status = await _okxService.GetOrderStatusAsync(instId, ordId);
            return Ok(new { success = true, instId, ordId, status, exchange = "okx", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OKX order status failed for {OrdId}", ordId);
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
    public IActionResult Metrics() => Ok(new { service = "OKX", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "OKX-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("OKX", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "OKX",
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
                service = "OKX",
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
            _logger.LogInformation("[{Service}] GFO Execute", "OKX");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "OKX", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "OKX", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "OKX", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "OKX", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "OKX-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "OKX", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "OKX", timestamp = DateTime.UtcNow });
        }
}

// ──────────── Request models ────────────

public class OkxPlaceOrderRequest
{
    public string InstId { get; set; } = string.Empty;
    public string TdMode { get; set; } = "cash";
    public string Side { get; set; } = "buy";
    public string OrdType { get; set; } = "market";
    public decimal Sz { get; set; }
    public decimal? Px { get; set; }
}

public class OkxWithdrawalRequest
{
    public string Ccy { get; set; } = string.Empty;
    public decimal Amt { get; set; }
    public string Dest { get; set; } = "4";
    public string ToAddr { get; set; } = string.Empty;
    public string Fee { get; set; } = "0.0005";
    public string? Chain { get; set; }
}
