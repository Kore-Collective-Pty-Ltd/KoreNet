namespace KoreExchange.Module.Models;

public sealed record ExchangeHealthStatus(string Status, DateTime CheckedAt);

public sealed record PlaceOrderRequest(string Market, string Side, decimal Price, decimal Quantity, string ClientOrderId);

public sealed record PlaceOrderResult(string OrderId, string Status, DateTime CreatedAt);

public sealed record CancelOrderResult(string OrderId, bool Cancelled, DateTime CancelledAt);

public sealed record OrderStatusResult(string OrderId, string Status, decimal FilledQuantity, decimal RemainingQuantity, DateTime UpdatedAt);

public sealed record OrderBookLevel(decimal Price, decimal Quantity);

public sealed record OrderBookSnapshot(string Market, IEnumerable<OrderBookLevel> Bids, IEnumerable<OrderBookLevel> Asks, DateTime Timestamp);

public sealed record TradeHistory(string TradeId, string Market, string Side, decimal Price, decimal Quantity, DateTime Timestamp);

public sealed record FxQuoteRequest(string BaseCurrency, string QuoteCurrency, decimal Amount);

public sealed record FxQuoteResult(string QuoteId, decimal Rate, decimal ConvertedAmount, DateTime ExpiresAt);

public sealed record FxExecutionRequest(string QuoteId, string SettlementAccount);

public sealed record FxExecutionResult(string ExecutionId, string Status, DateTime ExecutedAt);

public sealed record AtomicSwapRequest(string FromAsset, string ToAsset, decimal Amount, string DestinationAddress);

public sealed record AtomicSwapQuote(string QuoteId, decimal Rate, decimal Fee, DateTime ExpiresAt);

public sealed record AtomicSwapResult(string SwapId, string Status, DateTime CompletedAt);

public sealed record LiquidityPoolStatus(string PoolId, string AssetA, string AssetB, decimal TotalLiquidity, DateTime Timestamp);

public sealed record AddLiquidityRequest(string PoolId, string Asset, decimal Amount, string ProviderId);

public sealed record LiquidityAddResult(string PoolId, decimal SharesMinted, DateTime Timestamp);

public sealed record RemoveLiquidityRequest(string PoolId, decimal Shares, string ProviderId);

public sealed record LiquidityRemoveResult(string PoolId, decimal AmountRemoved, DateTime Timestamp);

public sealed record MarketTicker(string Market, decimal LastPrice, decimal Bid, decimal Ask, decimal Volume24h, DateTime Timestamp);

public sealed record Candlestick(
    string Market,
    string Interval,
    DateTime OpenTime,
    DateTime CloseTime,
    decimal Open,
    decimal High,
    decimal Low,
    decimal Close,
    decimal Volume);

public sealed record ExchangeTradeEvent(
    string TradeId,
    string Market,
    string Side,
    decimal Price,
    decimal Quantity,
    DateTime ExecutedAt);