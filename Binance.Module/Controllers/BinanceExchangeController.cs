using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Binance.Module.Services;

namespace Binance.Module.Controllers;

[ApiController]
[Route("api/v1/exchange/binance")]
[Authorize]
public class BinanceExchangeController : ControllerBase
{
    private readonly IBinanceExchangeService _service;
    private readonly ILogger<BinanceExchangeController> _logger;

    public BinanceExchangeController(IBinanceExchangeService service, ILogger<BinanceExchangeController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("orders")]
    public async Task<IActionResult> PlaceOrderAsync([FromBody] OrderRequest request)
    {
        var result = await _service.PlaceOrderAsync(request);
        return Ok(result);
    }

    [HttpDelete("orders/{orderId}")]
    public async Task<IActionResult> CancelOrderAsync([FromRoute] string orderId, string? tradingPair = null)
    {
        var result = await _service.CancelOrderAsync(orderId, tradingPair);
        return Ok(result);
    }

    [HttpGet("orders/{orderId}")]
    public async Task<IActionResult> GetOrderAsync([FromRoute] string orderId)
    {
        var result = await _service.GetOrderAsync(orderId);
        return Ok(result);
    }

    [HttpGet("orders/open")]
    public async Task<IActionResult> GetOpenOrdersAsync(string? tradingPair = null, string? limit = null)
    {
        var result = await _service.GetOpenOrdersAsync(tradingPair, limit);
        return Ok(result);
    }

    [HttpGet("trades")]
    public async Task<IActionResult> GetTradeHistoryAsync(string? tradingPair = null, string? from = null, string? to = null, string? limit = null)
    {
        var result = await _service.GetTradeHistoryAsync(tradingPair, from, to, limit);
        return Ok(result);
    }

    [HttpGet("ticker/{tradingPair}")]
    public async Task<IActionResult> GetTickerAsync([FromRoute] string tradingPair)
    {
        var result = await _service.GetTickerAsync(tradingPair);
        return Ok(result);
    }

    [HttpGet("orderbook/{tradingPair}")]
    public async Task<IActionResult> GetOrderBookAsync([FromRoute] string tradingPair, string? depth = null)
    {
        var result = await _service.GetOrderBookAsync(tradingPair, depth);
        return Ok(result);
    }

    [HttpGet("balances")]
    public async Task<IActionResult> GetBalancesAsync()
    {
        var result = await _service.GetBalancesAsync();
        return Ok(result);
    }

    [HttpPost("withdrawals")]
    public async Task<IActionResult> WithdrawAsync([FromBody] WithdrawRequest request)
    {
        var result = await _service.WithdrawAsync(request);
        return Ok(result);
    }

    [HttpGet("deposits")]
    public async Task<IActionResult> GetDepositsAsync(string? currency = null, string? limit = null)
    {
        var result = await _service.GetDepositsAsync(currency, limit);
        return Ok(result);
    }

    [HttpPost("transfer")]
    public async Task<IActionResult> TransferBetweenAccountsAsync(string? currency = null, string? amount = null, string? fromAccount = null, string? toAccount = null)
    {
        var result = await _service.TransferBetweenAccountsAsync(currency, amount, fromAccount, toAccount);
        return Ok(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync()
    {
        var healthy = await _service.GetHealthAsync();
        return healthy ? Ok(new { status = "healthy", version = "7.7.7" }) : StatusCode(503);
    }
}