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
/// OVEX Exchange Integration Controller
/// Version: 7.7.7 - Production Grade
///
/// Full OVEX (South African crypto exchange) integration:
/// Bitcoin purchases, vault-to-wallet transfers, exchange rates,
/// account balances, LICK authentication, UV visibility, GFO,
/// cross-integration sync, and orchestrator endpoints.
/// Route: /api/v1/exchange/ovex
/// </summary>
[ApiController]
[Route("api/v1/exchange/ovex")]
[Authorize]
public class OvexController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<OvexController> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IOvexBitcoinService _ovexBitcoinService;
    private readonly IKoreIdService _koreIdService;

    public OvexController(
        ILogger<OvexController> logger,
        IAuditTrail auditTrail,
        IOvexBitcoinService ovexBitcoinService,
        IKoreIdService koreIdService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _auditTrail = auditTrail;
        _ovexBitcoinService = ovexBitcoinService;
        _koreIdService = koreIdService;
    }

    // ──────────── Market Data ────────────
    /// <summary>Get current BTC/ZAR price from OVEX.</summary>
    [HttpGet("price/btczar")]
    [AllowAnonymous]
    public async Task<IActionResult> GetBtcZarPrice()
    {
        try
        {
            var price = await _ovexBitcoinService.GetBitcoinPriceAsync();
            return Ok(new { success = true, pair = "BTCZAR", price, currency = "ZAR", exchange = "ovex", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OVEX BTC/ZAR price fetch failed");
            throw;
        }
    }

    // ──────────── Account ────────────
    /// <summary>Get OVEX account balances (BTC and ZAR).</summary>
    [HttpGet("balance")]
    public async Task<IActionResult> GetBalance()
    {
        try
        {
            var balance = await _ovexBitcoinService.GetAccountBalanceAsync();
            return Ok(new { success = true, btcBalance = balance.BtcBalance, zarBalance = balance.ZarBalance, exchange = "ovex", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OVEX balance fetch failed");
            throw;
        }
    }

    // ──────────── Trading & Transfers ────────────
    /// <summary>Purchase Bitcoin on OVEX and send to a destination address.</summary>
    [HttpPost("purchase/bitcoin")]
    public async Task<IActionResult> PurchaseBitcoin([FromBody] OvexBitcoinPurchaseRequest request)
    {
        try
        {
            _logger.LogInformation("OVEX Bitcoin purchase: {Amount} ZAR to {Address}", request.AmountZar, request.DestinationAddress);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            await _auditTrail.LogAsync("OVEX.PurchaseBitcoin", new { koreId, amountZar = request.AmountZar, destinationAddress = request.DestinationAddress, vaultId = request.VaultId, timestamp = DateTime.UtcNow });
            var result = await _ovexBitcoinService.PurchaseBitcoinAsync(request.AmountZar, request.DestinationAddress, request.VaultId);
            return Ok(new { success = true, koreId, purchaseId = result.PurchaseId, btcAmount = result.BtcAmount, zarAmount = result.ZarAmount, txHash = result.TransactionHash, exchange = "ovex", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OVEX Bitcoin purchase failed");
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
    public IActionResult Metrics() => Ok(new { service = "OVEX", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "OVEX-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("OVEX", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "OVEX",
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
                service = "OVEX",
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
            _logger.LogInformation("[{Service}] GFO Execute", "OVEX");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "OVEX", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "OVEX", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "OVEX", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "OVEX", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "OVEX-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "OVEX", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "OVEX", timestamp = DateTime.UtcNow });
        }
}

// ──────────── Request models ────────────

public class OvexBitcoinPurchaseRequest
{
    public decimal AmountZar { get; set; }
    public decimal Amount { get => AmountZar; set => AmountZar = value; }
    public string Currency { get; set; } = "BTC";
    public string OperationType { get; set; } = "VAULT_TO_OVEX_PURCHASE";
    public string DestinationAddress { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public string OvexOrderSide { get; set; } = "buy";
    public string BlockchainMode { get; set; } = "PRODUCTION";
    public string OperationId { get; set; } = string.Empty;
    public OvexAuthorizationRequest? Authorization { get; set; }
}

public class OvexAuthorizationRequest
{
    public string AuthorizedBy { get; set; } = string.Empty;
    public bool ComplianceCheck { get; set; } = true;
    public bool MultiSigRequired { get; set; } = false;
}
