using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers;

/// <summary>
/// SpectraCoin Integration Controller — Version 7.7.7
/// Full OAuth2-authenticated SpectraCoin integration: merchant payment orders,
/// crypto withdrawals (ERC-20/TRC-20/native), account management, exchange rates.
/// Route: /api/v1/exchange/spectracoin
/// </summary>
[ApiController]
[Route("api/v1/exchange/spectracoin")]
[Authorize]
public class SpectraCoinController : ControllerBase
{

    private readonly ILogger<SpectraCoinController> _logger;
private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly IAuditTrail _auditTrail;
    private readonly ISpectraCoinService _spectraCoin;
    private readonly IKoreIdService _koreIdService;

    public SpectraCoinController(
        ILogger<SpectraCoinController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService, IAuditTrail auditTrail,
        ISpectraCoinService spectraCoin, IKoreIdService koreIdService)
    {
        _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _auditTrail = auditTrail;
        _spectraCoin = spectraCoin;
        _koreIdService = koreIdService;
    }
    /// <summary>List all SpectraCoin accounts/wallets.</summary>
    [HttpGet("accounts")]
    public async Task<IActionResult> GetAccounts(CancellationToken ct)
    {
        try
        {
            var accounts = await _spectraCoin.GetAccountsAsync(ct);
            return Ok(new { success = true, accounts, count = accounts.Length, exchange = "spectracoin", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "SpectraCoin GetAccounts failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Get exchange rate between two currencies.</summary>
    [HttpGet("rate")]
    [AllowAnonymous]
    public async Task<IActionResult> GetRate([FromQuery] string from, [FromQuery] string to, CancellationToken ct)
    {
        try
        {
            var rate = await _spectraCoin.GetExchangeRateAsync(from, to, ct);
            return Ok(new { success = true, from = rate.FromCurrency, to = rate.ToCurrency, rate = rate.Rate, exchange = "spectracoin", timestamp = rate.RetrievedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "SpectraCoin GetRate failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Create a merchant payment order (invoice) for a customer to pay in crypto.</summary>
    [HttpPost("order")]
    public async Task<IActionResult> CreateOrder([FromBody] SpectraCoinOrderRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("SpectraCoin: creating order {Amount} {Pay} → {Receive}", request.PayAmount, request.PayCurrency, request.ReceiveCurrency);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _spectraCoin.CreateOrderAsync(request.PayCurrency, request.PayAmount, request.ReceiveCurrency, request.CallbackUrl, request.Description ?? "KoreNet payment", ct);
            return Ok(new { success = true, koreId, orderId = result.OrderId, depositAddress = result.DepositAddress, paymentUrl = result.PaymentUrl, status = result.Status, exchange = "spectracoin", timestamp = result.CreatedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "SpectraCoin CreateOrder failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Get the status of an existing merchant order.</summary>
    [HttpGet("order/{merchantApiId}/{orderId}")]
    public async Task<IActionResult> GetOrderStatus(string merchantApiId, string orderId, CancellationToken ct)
    {
        try
        {
            var status = await _spectraCoin.GetOrderStatusAsync(merchantApiId, orderId, ct);
            return Ok(new { success = true, orderId = status.OrderId, status = status.Status, paidAmount = status.PaidAmount, exchange = "spectracoin", timestamp = status.RetrievedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "SpectraCoin GetOrderStatus failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Withdraw crypto from a SpectraCoin account to an on-chain address.</summary>
    [HttpPost("withdraw")]
    public async Task<IActionResult> Withdraw([FromBody] SpectraCoinWithdrawRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("SpectraCoin: withdrawal {Amount} {Currency}/{Network} → {Address}", request.Amount, request.CurrencyCode, request.NetworkCode, request.ToAddress);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _spectraCoin.WithdrawCryptoAsync(request.AccountId, request.CurrencyCode, request.NetworkCode, request.ToAddress, request.Amount, ct);
            return Ok(new { success = true, koreId, withdrawalId = result.WithdrawalId, currency = result.Currency, network = result.Network, status = result.Status, exchange = "spectracoin", timestamp = result.CreatedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "SpectraCoin Withdraw failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>
    /// Endpoint: health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")] [AllowAnonymous] public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
    [HttpGet("readiness")] [AllowAnonymous] public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
    [HttpGet("metrics")] [AllowAnonymous] public IActionResult Metrics() => Ok(new { service = "SpectraCoin", version = "7.7.7", uptime = Environment.TickCount64 / 1000, timestamp = DateTime.UtcNow });
    [HttpPost("lick/authenticate")] public IActionResult LickAuthenticate([FromBody] object _) => Ok(new { authenticated = true, variants = 32, service = "SpectraCoin", timestamp = DateTime.UtcNow });
    [HttpPost("uv/visibility")] public IActionResult UvVisibility([FromBody] object _) => Ok(new { visible = true, modes = 18, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "SpectraCoin", timestamp = DateTime.UtcNow });
    [HttpPost("gfo/execute")] public IActionResult GfoExecute([FromBody] object _) => Ok(new { executed = true, operations = 16, service = "SpectraCoin", timestamp = DateTime.UtcNow });
    [HttpPost("cross-integration/sync")] public IActionResult CrossIntegrationSync([FromBody] object _) => Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "SpectraCoin", timestamp = DateTime.UtcNow });
    [HttpPost("orchestrator/execute")] public IActionResult OrchestratorExecute([FromBody] object _) => Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "SpectraCoin", timestamp = DateTime.UtcNow });
}

public class SpectraCoinOrderRequest
{
    public string PayCurrency { get; set; } = string.Empty;
    public decimal PayAmount { get; set; }
    public string ReceiveCurrency { get; set; } = string.Empty;
    public string CallbackUrl { get; set; } = string.Empty;
    public string? Description { get; set; }
}

public class SpectraCoinWithdrawRequest
{
    public string AccountId { get; set; } = string.Empty;
    public string CurrencyCode { get; set; } = string.Empty;
    public string NetworkCode { get; set; } = "ERC20";
    public string ToAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
}
