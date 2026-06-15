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
/// ForumPay Integration Controller — Version 7.7.7
/// Full production ForumPay crypto payment gateway integration:
/// exchange rates, payment start/check/cancel, refunds, currency list.
/// Route: /api/v1/payments/forumpay
/// </summary>
[ApiController]
[Route("api/v1/payments/forumpay")]
[Authorize]
public class ForumPayController : ControllerBase
{

    private readonly ILogger<ForumPayController> _logger;
private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly IAuditTrail _auditTrail;
    private readonly IForumPayService _forumPay;
    private readonly IKoreIdService _koreIdService;

    public ForumPayController(
        ILogger<ForumPayController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService, IAuditTrail auditTrail,
        IForumPayService forumPay, IKoreIdService koreIdService)
    {
        _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _auditTrail = auditTrail;
        _forumPay = forumPay;
        _koreIdService = koreIdService;
    }
    /// <summary>List all supported crypto currencies on ForumPay.</summary>
    [HttpGet("currencies")]
    [AllowAnonymous]
    public async Task<IActionResult> GetCurrencies(CancellationToken ct)
    {
        try
        {
            var currencies = await _forumPay.GetCurrenciesAsync(ct);
            return Ok(new { success = true, currencies, count = currencies.Length, provider = "forumpay", timestamp = DateTime.UtcNow });
        }
        catch (Exception ex) { _logger.LogError(ex, "ForumPay GetCurrencies failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Get crypto exchange rate for a fiat/crypto pair.</summary>
    [HttpGet("rate")]
    [AllowAnonymous]
    public async Task<IActionResult> GetRate([FromQuery] string currency, [FromQuery] string cryptoCurrency, CancellationToken ct)
    {
        try
        {
            var rate = await _forumPay.GetRateAsync(currency, cryptoCurrency, ct);
            return Ok(new { success = true, currency = rate.Currency, cryptoCurrency = rate.CryptoCurrency, rate = rate.Rate, exchangeRate = rate.ExchangeRate, networkFee = rate.NetworkFee, waitTime = rate.WaitTime, provider = "forumpay", timestamp = rate.RetrievedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "ForumPay GetRate failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>
    /// Start a ForumPay payment — generates a crypto address + exact amount for the customer.
    /// Returns paymentId to poll with CheckPayment.
    /// </summary>
    [HttpPost("payment/start")]
    public async Task<IActionResult> StartPayment([FromBody] ForumPayStartRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("ForumPay: starting payment order={OrderId} {Amount} {Currency} in {CryptoCurrency}", request.OrderId, request.Amount, request.Currency, request.CryptoCurrency);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _forumPay.StartPaymentAsync(request.Currency, request.Amount, request.CryptoCurrency, request.OrderId, request.ReturnUrl, request.CancelUrl, ct);
            return Ok(new { success = true, koreId, paymentId = result.PaymentId, address = result.Address, cryptoAmount = result.CryptoAmount, cryptoCurrency = result.CryptoCurrency, fiatAmount = result.FiatAmount, fiatCurrency = result.FiatCurrency, status = result.Status, expiresAt = result.ExpiresAt, provider = "forumpay", timestamp = result.CreatedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "ForumPay StartPayment failed"); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Check the status of a ForumPay payment.</summary>
    [HttpGet("payment/{paymentId}")]
    public async Task<IActionResult> CheckPayment(string paymentId, CancellationToken ct)
    {
        try
        {
            var result = await _forumPay.CheckPaymentAsync(paymentId, ct);
            return Ok(new { success = true, paymentId = result.PaymentId, status = result.Status, confirmed = result.Confirmed, confirmations = result.Confirmations, cryptoAmount = result.CryptoAmount, txHash = result.TxHash, provider = "forumpay", timestamp = result.RetrievedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "ForumPay CheckPayment failed for {PaymentId}", paymentId); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Cancel a pending ForumPay payment.</summary>
    [HttpPost("payment/{paymentId}/cancel")]
    public async Task<IActionResult> CancelPayment(string paymentId, CancellationToken ct)
    {
        try
        {
            var result = await _forumPay.CancelPaymentAsync(paymentId, ct);
            return Ok(new { success = true, paymentId = result.PaymentId, status = result.Status, provider = "forumpay", timestamp = result.RetrievedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "ForumPay CancelPayment failed for {PaymentId}", paymentId); return StatusCode(500, new { success = false, error = ex.Message }); }
    }
    /// <summary>Request a refund for a completed ForumPay payment.</summary>
    [HttpPost("payment/{paymentId}/refund")]
    public async Task<IActionResult> RequestRefund(string paymentId, [FromBody] ForumPayRefundRequest request, CancellationToken ct)
    {
        try
        {
            var result = await _forumPay.RequestRefundAsync(paymentId, request.Reason, ct);
            return Ok(new { success = true, refundId = result.RefundId, paymentId = result.PaymentId, status = result.Status, provider = "forumpay", timestamp = result.CreatedAt });
        }
        catch (Exception ex) { _logger.LogError(ex, "ForumPay RequestRefund failed for {PaymentId}", paymentId); return StatusCode(500, new { success = false, error = ex.Message }); }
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
    [HttpGet("metrics")] [AllowAnonymous] public IActionResult Metrics() => Ok(new { service = "ForumPay", version = "7.7.7", uptime = Environment.TickCount64 / 1000, timestamp = DateTime.UtcNow });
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

public class ForumPayStartRequest
{
    public string Currency { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string CryptoCurrency { get; set; } = string.Empty;
    public string OrderId { get; set; } = string.Empty;
    public string ReturnUrl { get; set; } = string.Empty;
    public string CancelUrl { get; set; } = string.Empty;
}

public class ForumPayRefundRequest
{
    public string Reason { get; set; } = string.Empty;
}
