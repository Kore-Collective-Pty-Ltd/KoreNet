using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers;

/// <summary>
/// Coinbase Integration Controller — Version 7.7.7
/// Full production Coinbase integration using the Advanced Trade API + Wallet API:
/// accounts, spot prices, send money, transaction status, orders (place/get/cancel),
/// and API credential creation (keys stored in Azure Key Vault).
/// Route: /api/v1/exchange/coinbase
/// </summary>
[ApiController]
[Route("api/v1/exchange/coinbase")]
[Authorize]
public class CoinbaseController : ControllerBase
{

    private readonly ILogger<CoinbaseController> _logger;
private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly IAuditTrail _auditTrail;
    private readonly ICoinbaseService _coinbase;
    private readonly IKoreIdService _koreIdService;

    public CoinbaseController(
        ILogger<CoinbaseController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService, IAuditTrail auditTrail,
        ICoinbaseService coinbase, IKoreIdService koreIdService)
    {
        _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _auditTrail = auditTrail;
        _coinbase = coinbase;
        _koreIdService = koreIdService;
    }

    // ──────────── Wallet Accounts ────────────
    /// <summary>List all Coinbase wallet accounts for the authenticated user.</summary>
    [HttpGet("accounts")]
    public async Task<IActionResult> GetAccounts(CancellationToken ct)
    {
        try
        {
            var accounts = await _coinbase.GetAccountsAsync(ct);
            return Ok(new { success = true, accounts, count = accounts.Length, exchange = "coinbase", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "Coinbase GetAccounts failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Get a specific Coinbase wallet account by ID.</summary>
    [HttpGet("accounts/{accountId}")]
    public async Task<IActionResult> GetAccount(string accountId, CancellationToken ct)
    {
        try
        {
            var account = await _coinbase.GetAccountAsync(accountId, ct);
            return Ok(new { success = true, account, exchange = "coinbase", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "Coinbase GetAccount failed for {AccountId}", accountId); return StatusCode(500, new { success = false, error = ex.Message }); }
    }

    // ──────────── Market Data ────────────
    /// <summary>Get spot price for a currency pair (e.g., BTC-USD, ETH-USD).</summary>
    [HttpGet("price/{currencyPair}")]
    [AllowAnonymous]
    public async Task<IActionResult> GetSpotPrice(string currencyPair, CancellationToken ct)
    {
        try
        {
            var price = await _coinbase.GetSpotPriceAsync(currencyPair, ct);
            return Ok(new { success = true, currencyPair = price.CurrencyPair, amount = price.Amount, baseCurrency = price.BaseCurrency, quoteCurrency = price.QuoteCurrency, exchange = "coinbase", timestamp = price.RetrievedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "Coinbase GetSpotPrice failed for {CurrencyPair}", currencyPair); return StatusCode(500, new { success = false, error = ex.Message }); }
    }

    // ──────────── Wallet Transactions (Send) ────────────
    /// <summary>
    /// Send crypto from a Coinbase wallet account to an address or email.
    /// Provide a unique idem (idempotency key) to safely retry without double-sending.
    /// </summary>
    [HttpPost("accounts/{accountId}/send")]
    public async Task<IActionResult> SendMoney(string accountId, [FromBody] CoinbaseSendRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Coinbase: sending {Amount} {Currency} from account {AccountId} to {ToAddress}", request.Amount, request.Currency, accountId, request.ToAddress);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var idem = string.IsNullOrEmpty(request.Idem) ? Guid.NewGuid().ToString() : request.Idem;
            var result = await _coinbase.SendMoneyAsync(accountId, request.ToAddress, request.Amount, request.Currency, request.Description ?? "KoreNet transfer", idem, ct);
            return Ok(new { success = true, koreId, transactionId = result.Id, type = result.Type, status = result.Status, amount = result.Amount, currency = result.Currency, network = result.Network, exchange = "coinbase", timestamp = result.CreatedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "Coinbase SendMoney failed for account {AccountId}", accountId); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Get a specific wallet transaction by ID.</summary>
    [HttpGet("accounts/{accountId}/transactions/{transactionId}")]
    public async Task<IActionResult> GetTransaction(string accountId, string transactionId, CancellationToken ct)
    {
        try
        {
            var result = await _coinbase.GetTransactionAsync(accountId, transactionId, ct);
            return Ok(new { success = true, transaction = result, exchange = "coinbase", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "Coinbase GetTransaction failed for {TransactionId}", transactionId); return StatusCode(500, new { success = false, error = ex.Message }); }
    }

    // ──────────── Advanced Trade Orders ────────────
    /// <summary>
    /// Place an Advanced Trade order (spot/limit) on Coinbase.
    /// productId: e.g. "BTC-USD". side: "BUY"|"SELL". orderType: "MARKET"|"LIMIT".
    /// </summary>
    [HttpPost("orders")]
    public async Task<IActionResult> PlaceOrder([FromBody] CoinbaseOrderRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Coinbase Advanced Trade: {Side} {OrderType} order on {ProductId} size={BaseSize}", request.Side, request.OrderType, request.ProductId, request.BaseSize);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var clientOrderId = string.IsNullOrEmpty(request.ClientOrderId) ? $"KORE-{Guid.NewGuid():N}" : request.ClientOrderId;
            var orderType = request.OrderType.StartsWith("LIMIT", StringComparison.OrdinalIgnoreCase)
                ? "LIMIT_LIMIT_GTC" : "MARKET_MARKET_IOC";
            var result = await _coinbase.PlaceAdvancedTradeOrderAsync(request.ProductId, request.Side, orderType, request.BaseSize, request.LimitPrice, clientOrderId, ct);
            return Ok(new { success = true, koreId, orderId = result.OrderId, clientOrderId = result.ClientOrderId, productId = result.ProductId, side = result.Side, status = result.Status, filledSize = result.FilledSize, averageFilledPrice = result.AverageFilledPrice, exchange = "coinbase", timestamp = result.CreatedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "Coinbase PlaceOrder failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Get an Advanced Trade order by order ID.</summary>
    [HttpGet("orders/{orderId}")]
    public async Task<IActionResult> GetOrder(string orderId, CancellationToken ct)
    {
        try
        {
            var result = await _coinbase.GetOrderAsync(orderId, ct);
            return Ok(new { success = true, order = result, exchange = "coinbase", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "Coinbase GetOrder failed for {OrderId}", orderId); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Cancel an open Advanced Trade order.</summary>
    [HttpDelete("orders/{orderId}")]
    public async Task<IActionResult> CancelOrder(string orderId, CancellationToken ct)
    {
        try
        {
            var cancelled = await _coinbase.CancelOrderAsync(orderId, ct);
            return Ok(new { success = cancelled, orderId, exchange = "coinbase", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "Coinbase CancelOrder failed for {OrderId}", orderId); return StatusCode(500, new { success = false, error = ex.Message }); }
    }

    // ──────────── API Credential Management ────────────
    /// <summary>
    /// Create new Coinbase API credentials for production use.
    /// The secret is returned ONCE and must be stored in Azure Key Vault immediately.
    /// Reference: Coinbase:ApiKey and Coinbase:ApiSecret in appsettings / Key Vault.
    /// </summary>
    [HttpPost("credentials/create")]
    [Authorize(Roles = "superadmin,governance.override")]
    public async Task<IActionResult> CreateApiCredentials([FromBody] CoinbaseCreateCredentialsRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Coinbase: creating API credentials nickname={Nickname}", request.Nickname);
            var defaultScopes = request.Scopes?.Length > 0 ? request.Scopes
                : new[] { "wallet:accounts:read", "wallet:transactions:read", "wallet:transactions:send", "wallet:buys:create", "wallet:sells:create", "advanced_trade" };

            var result = await _coinbase.CreateApiCredentialsAsync(request.Nickname, defaultScopes, ct);

            return Ok(new
            {
                success = true,
                apiKeyId = result.ApiKeyId,
                apiSecret = result.ApiSecret, // returned once — caller MUST store in Azure Key Vault
                nickname = result.Nickname,
                scopes = result.Scopes,
                keyVaultNote = result.KeyVaultNote,
                configKeys = new
                {
                    apiKey = "Coinbase:ApiKey",
                    apiSecret = "Coinbase:ApiSecret",
                    keyVaultRefApiKey = "<KV:COINBASE-API-KEY>",
                    keyVaultRefApiSecret = "<KV:COINBASE-API-SECRET>"
                },
                exchange = "coinbase",
                timestamp = result.CreatedAt
            });
        }
        catch (Exception ex) { _logger.LogError(ex, "Coinbase CreateApiCredentials failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>
    /// Endpoint: health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")] [AllowAnonymous] public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
    [HttpGet("readiness")] [AllowAnonymous] public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    [HttpGet("metrics")] [AllowAnonymous] public IActionResult Metrics() => Ok(new { service = "Coinbase", version = "7.7.7", uptime = Environment.TickCount64 / 1000, timestamp = DateTime.UtcNow });
    [HttpPost("lick/authenticate")]
    public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "lick/authenticate", request, ct);
    [HttpPost("uv/visibility")]
    public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "uv/visibility", request, ct);
    [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
    [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
    [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}

public class CoinbaseSendRequest
{
    public string ToAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string? Description { get; set; }
    public string? Idem { get; set; }
}

public class CoinbaseOrderRequest
{
    public string ProductId { get; set; } = string.Empty;
    public string Side { get; set; } = "BUY";
    public string OrderType { get; set; } = "MARKET";
    public decimal BaseSize { get; set; }
    public decimal? LimitPrice { get; set; }
    public string? ClientOrderId { get; set; }
}

public class CoinbaseCreateCredentialsRequest
{
    public string Nickname { get; set; } = "KoreNet-Production";
    public string[]? Scopes { get; set; }
}
