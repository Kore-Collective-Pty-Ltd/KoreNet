using ExchangeLiquidity.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace ExchangeLiquidity.Module.Controllers;

[ApiController]
[Route("api/v1/exchange")]
public class BridgeExchangeController : ControllerBase
{
    private readonly IExchangeLiquidityService _service;
    private readonly ILogger<BridgeExchangeController> _logger;

    public BridgeExchangeController(
        IExchangeLiquidityService service,
        ILogger<BridgeExchangeController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpGet("kraken/balance/{asset}")]
    public async Task<IActionResult> GetKrakenBalance(string asset, CancellationToken ct)
    {
        var result = await _service.GetKrakenBalanceAsync(asset, ct);
        return Ok(new
        {
            success = result.Success,
            asset = result.Asset,
            availableBalance = result.AvailableBalance.ToString(),
            lockedBalance = result.LockedBalance.ToString(),
            totalBalance = result.TotalBalance.ToString(),
            errorMessage = result.ErrorMessage
        });
    }

    [HttpPost("rates")]
    public async Task<IActionResult> GetRates([FromBody] RatesRequest body, CancellationToken ct)
    {
        var result = await _service.GetExchangeRatesAsync(
            body.BaseAsset, body.QuoteAsset, body.Exchanges ?? new[] { "kraken" }, ct);
        return Ok(new
        {
            success = result.Success,
            bestBid = result.BestBid.ToString(),
            bestAsk = result.BestAsk.ToString(),
            bestExchange = result.BestExchange,
            rates = result.Rates.Select(r => new
            {
                exchange = r.Exchange,
                bid = r.Bid.ToString(),
                ask = r.Ask.ToString(),
                last = r.Last.ToString()
            }),
            errorMessage = (string?)null
        });
    }

    [HttpPost("kraken/order")]
    public async Task<IActionResult> PlaceKrakenOrder([FromBody] KrakenOrderRequest body, CancellationToken ct)
    {
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var result = await _service.PlaceKrakenOrderAsync(
            new PlaceKrakenOrderRequest(
                body.BaseAsset, body.QuoteAsset, body.Side, body.OrderType,
                decimal.Parse(body.Volume),
                string.IsNullOrEmpty(body.Price) ? null : decimal.Parse(body.Price),
                body.ClientOrderId ?? Guid.NewGuid().ToString("N")[..16],
                Request.Headers["x-lick-sig"].FirstOrDefault() ?? "",
                ts), ct);
        return Ok(new
        {
            success = result.Success,
            orderId = result.OrderId,
            status = result.Status,
            filledQuantity = result.FilledQuantity.ToString(),
            averagePrice = result.AveragePrice.ToString(),
            errorMessage = result.ErrorMessage
        });
    }

    [HttpGet("kraken/order/{orderId}")]
    public async Task<IActionResult> GetKrakenOrderStatus(string orderId, CancellationToken ct)
    {
        var result = await _service.GetKrakenOrderStatusAsync(orderId, ct);
        return Ok(new
        {
            success = result.Success,
            orderId = result.OrderId,
            status = result.Status,
            filledQuantity = result.FilledQuantity.ToString(),
            remainingQuantity = result.RemainingQuantity.ToString(),
            averagePrice = result.AveragePrice.ToString(),
            errorMessage = result.ErrorMessage
        });
    }

    [HttpGet("kraken/withdrawal-methods/{asset}/{network}")]
    public async Task<IActionResult> GetWithdrawalMethods(string asset, string network, CancellationToken ct)
    {
        var result = await _service.GetKrakenWithdrawalMethodsAsync(asset, network, ct);
        return Ok(new
        {
            success = result.Success,
            selectedMethod = result.SelectedMethod,
            methods = result.Methods.Select(m => new
            {
                asset = m.Asset,
                method = m.Method,
                network = m.Network,
                minimumAmount = m.MinimumAmount.ToString(),
                fee = m.Fee.ToString()
            }),
            errorMessage = result.ErrorMessage
        });
    }

    [HttpPost("kraken/withdraw")]
    public async Task<IActionResult> WithdrawFromKraken([FromBody] KrakenWithdrawRequest body, CancellationToken ct)
    {
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var result = await _service.WithdrawFromKrakenAsync(
            new WithdrawRequest(
                body.Asset,
                decimal.Parse(body.Amount),
                body.DestinationAddress,
                body.Network,
                Request.Headers["x-lick-sig"].FirstOrDefault() ?? "",
                ts,
                body.WithdrawalKey), ct);
        return Ok(new
        {
            success = result.Success,
            withdrawalId = result.WithdrawalId,
            txHash = result.TxHash,
            fee = result.Fee.ToString(),
            status = result.Status,
            errorMessage = result.ErrorMessage
        });
    }

    [HttpGet("kraken/withdrawal/{asset}/{withdrawalReference}")]
    public async Task<IActionResult> GetWithdrawalStatus(
        string asset, string withdrawalReference, CancellationToken ct)
    {
        var result = await _service.GetKrakenWithdrawalStatusAsync(asset, withdrawalReference, ct);
        return Ok(new
        {
            success = result.Success,
            status = result.Status,
            txHash = result.TxHash,
            amount = result.Amount.ToString(),
            fee = result.Fee.ToString(),
            errorMessage = result.ErrorMessage
        });
    }

    [HttpGet("kraken/ledger/{asset}")]
    public async Task<IActionResult> GetKrakenLedger(
        string asset, [FromQuery] string type = "all", [FromQuery] int limit = 50, CancellationToken ct = default)
    {
        var result = await _service.GetKrakenLedgerAsync(asset, type, limit, ct);
        return Ok(new
        {
            success = result.Success,
            totalCount = result.TotalCount,
            entries = result.Entries.Select(e => new
            {
                entryId = e.EntryId,
                asset = e.Asset,
                amount = e.Amount.ToString(),
                fee = e.Fee.ToString(),
                balance = e.Balance.ToString(),
                entryType = e.EntryType
            }),
            errorMessage = result.ErrorMessage
        });
    }

    [HttpPost("fulfill/eth")]
    public async Task<IActionResult> FulfillEthOrder([FromBody] FulfillEthRequestBody body, CancellationToken ct)
    {
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var result = await _service.FulfillEthOrderAsync(
            new FulfillEthRequest(
                body.OrderId,
                decimal.Parse(body.Amount),
                body.DestinationAddress,
                body.Network ?? "ethereum",
                body.SourceExchange ?? "kraken",
                Request.Headers["x-lick-sig"].FirstOrDefault() ?? "",
                ts), ct);
        return Ok(new
        {
            success = result.Success,
            fulfillmentId = result.FulfillmentId,
            amountFulfilled = result.AmountFulfilled.ToString(),
            txHash = result.TxHash,
            sourceExchange = result.SourceExchange,
            fee = result.Fee.ToString(),
            status = result.Status,
            errorMessage = result.ErrorMessage
        });
    }

    public record RatesRequest(string BaseAsset, string QuoteAsset, string[]? Exchanges);
    public record KrakenOrderRequest(
        string BaseAsset, string QuoteAsset, string Side, string OrderType,
        string Volume, string? Price, string? ClientOrderId);
    public record KrakenWithdrawRequest(
        string Asset, string Amount, string DestinationAddress, string Network, string? WithdrawalKey);
    public record FulfillEthRequestBody(
        string OrderId, string Amount, string DestinationAddress,
        string? Network, string? SourceExchange);
}
