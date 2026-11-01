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
    /// <summary>
    /// Withdraw crypto from a SpectraCoin account to an on-chain address. Requires an approved
    /// maker-checker request (POST /api/v1/approvals/crypto-withdrawals with venue "spectracoin")
    /// matching this exact account, currency, network, amount and address. The approval is
    /// consumed before SpectraCoin is contacted; a refusal returns 403 with the gate's code.
    /// </summary>
    /// <response code="200">Withdrawal submitted to SpectraCoin</response>
    /// <response code="400">Malformed withdrawal request</response>
    /// <response code="401">Unauthenticated</response>
    /// <response code="403">Maker-checker approval refused; nothing was sent</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("withdraw")]
    public async Task<IActionResult> Withdraw([FromBody] SpectraCoinWithdrawRequest request, CancellationToken ct)
    {
        if (request is null ||
            string.IsNullOrWhiteSpace(request.AccountId) ||
            string.IsNullOrWhiteSpace(request.CurrencyCode) ||
            string.IsNullOrWhiteSpace(request.NetworkCode) ||
            string.IsNullOrWhiteSpace(request.ToAddress) ||
            request.Amount <= 0)
        {
            return BadRequest(new { success = false, error = "accountId, currencyCode, networkCode, toAddress and a positive amount are required." });
        }

        var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        if (string.IsNullOrWhiteSpace(koreId))
            koreId = $"SCW-{Guid.NewGuid():N}";

        try
        {
            _logger.LogInformation("SpectraCoin: withdrawal {KoreId} {Amount} {Currency}/{Network} requested against approval {ApprovalRequestId}",
                koreId, request.Amount, request.CurrencyCode, request.NetworkCode, request.ApprovalRequestId);
            var result = await _spectraCoin.WithdrawCryptoAsync(
                request.AccountId, request.CurrencyCode, request.NetworkCode, request.ToAddress, request.Amount,
                request.ApprovalRequestId, koreId, ct);
            return Ok(new { success = true, koreId, withdrawalId = result.WithdrawalId, currency = result.Currency, network = result.Network, status = result.Status, approvalRequestId = request.ApprovalRequestId, exchange = "spectracoin", timestamp = result.CreatedAt });
        }
        catch (CryptoWithdrawalApprovalRefusedException refused)
        {
            return StatusCode(StatusCodes.Status403Forbidden, new
            {
                success = false,
                koreId,
                code = refused.Decision.Code,
                error = refused.Decision.Reason,
                approvalRequestId = refused.Decision.ApprovalRequestId,
                fundsMoved = false,
                exchange = "spectracoin"
            });
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { success = false, koreId, error = ex.Message });
        }
        catch (Exception ex) { _logger.LogError(ex, "SpectraCoin Withdraw failed {KoreId}", koreId); return StatusCode(500, new { success = false, koreId, error = ex.Message }); }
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
    [HttpGet("metrics")] [AllowAnonymous] public IActionResult Metrics() => Ok(new { service = "SpectraCoin", version = "7.7.7", uptime = Environment.TickCount64 / 1000, timestamp = DateTime.UtcNow });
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

    /// <summary>Approved maker-checker request (venue "spectracoin") authorising exactly this withdrawal.</summary>
    public string? ApprovalRequestId { get; set; }
}
