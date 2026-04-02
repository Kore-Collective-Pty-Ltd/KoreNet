using KoreExchange.Module.Models;

namespace KoreExchange.Module.Services;

/// <summary>
/// KoreExchange Service Interface
/// Version 77.7.7 — Sovereign Production Exchange Engine
/// </summary>
public interface IExchangeService
{
    Task<ExchangeHealthStatus> GetHealthAsync();

    // Spot trading
    Task<PlaceOrderResult>   PlaceSpotOrderAsync(PlaceOrderRequest request, CancellationToken ct = default);
    Task<CancelOrderResult>  CancelOrderAsync(string orderId, string market, CancellationToken ct = default);
    Task<OrderStatusResult>  GetOrderStatusAsync(string orderId, CancellationToken ct = default);
    Task<OrderBookSnapshot>  GetOrderBookAsync(string market, int depth = 20, CancellationToken ct = default);
    Task<List<TradeHistory>> GetTradeHistoryAsync(string market, int limit = 100, CancellationToken ct = default);

    // FX / cross-currency
    Task<FxQuoteResult>      GetFxQuoteAsync(FxQuoteRequest request, CancellationToken ct = default);
    Task<FxExecutionResult>  ExecuteFxConversionAsync(FxExecutionRequest request, CancellationToken ct = default);

    // Atomic swaps (cross-chain)
    Task<AtomicSwapQuote>    GetAtomicSwapQuoteAsync(AtomicSwapRequest request, CancellationToken ct = default);
    Task<AtomicSwapResult>   ExecuteAtomicSwapAsync(AtomicSwapRequest request, CancellationToken ct = default);

    // Liquidity bridge
    Task<LiquidityPoolStatus> GetLiquidityPoolStatusAsync(string poolId, CancellationToken ct = default);
    Task<LiquidityAddResult>  AddLiquidityAsync(AddLiquidityRequest request, CancellationToken ct = default);
    Task<LiquidityRemoveResult> RemoveLiquidityAsync(RemoveLiquidityRequest request, CancellationToken ct = default);

    // Market data
    Task<MarketTicker>       GetTickerAsync(string market, CancellationToken ct = default);
    Task<List<MarketTicker>> GetAllTickersAsync(CancellationToken ct = default);
    Task<List<Candlestick>>  GetCandlesticksAsync(string market, string interval, int limit = 200, CancellationToken ct = default);

    // ML training data feed
    Task EmitMlTrainingEventAsync(ExchangeTradeEvent tradeEvent, CancellationToken ct = default);
}
