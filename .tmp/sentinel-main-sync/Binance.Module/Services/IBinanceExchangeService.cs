namespace Binance.Module.Services;

public interface IBinanceExchangeService
{
    Task<ExchangeResult> PlaceOrderAsync(OrderRequest request, CancellationToken ct = default);
    Task<ExchangeResult> CancelOrderAsync(string orderId, string tradingPair, CancellationToken ct = default);
    Task<OrderInfo?> GetOrderAsync(string orderId, CancellationToken ct = default);
    Task<List<OrderInfo>> GetOpenOrdersAsync(string? tradingPair, int limit = 100, CancellationToken ct = default);
    Task<List<TradeInfo>> GetTradeHistoryAsync(string tradingPair, DateTime? from, DateTime? to, int limit = 100, CancellationToken ct = default);
    Task<TickerInfo> GetTickerAsync(string tradingPair, CancellationToken ct = default);
    Task<OrderBookInfo> GetOrderBookAsync(string tradingPair, int depth = 20, CancellationToken ct = default);
    Task<List<BalanceInfo>> GetBalancesAsync(CancellationToken ct = default);
    Task<ExchangeResult> WithdrawAsync(WithdrawRequest request, CancellationToken ct = default);
    Task<List<DepositInfo>> GetDepositsAsync(string? currency, int limit = 100, CancellationToken ct = default);
    Task<ExchangeResult> TransferBetweenAccountsAsync(string currency, decimal amount, string fromAccount, string toAccount, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record OrderRequest(string TradingPair, string Side, string OrderType, decimal Quantity, decimal? Price, string? ClientOrderId, string LickSignature);
public record ExchangeResult(bool Success, string OperationId, string Status, string? OrderId, string? TransactionHash, DateTime Timestamp, string? ErrorMessage);
public record OrderInfo(string OrderId, string TradingPair, string Side, string OrderType, decimal Quantity, decimal? Price, decimal FilledQuantity, string Status, DateTime CreatedAt);
public record TradeInfo(string TradeId, string OrderId, string TradingPair, string Side, decimal Price, decimal Quantity, decimal Fee, string FeeCurrency, DateTime ExecutedAt);
public record TickerInfo(string TradingPair, decimal LastPrice, decimal BidPrice, decimal AskPrice, decimal Volume24h, decimal High24h, decimal Low24h, decimal Change24hPct, DateTime Timestamp);
public record OrderBookInfo(string TradingPair, List<PriceLevel> Bids, List<PriceLevel> Asks, DateTime Timestamp);
public record PriceLevel(decimal Price, decimal Quantity);
public record BalanceInfo(string Currency, decimal Available, decimal Frozen, decimal Total);
public record WithdrawRequest(string Currency, decimal Amount, string DestinationAddress, string Network, string LickSignature);
public record DepositInfo(string DepositId, string Currency, decimal Amount, string FromAddress, string Network, string Status, string? TxHash, DateTime CreatedAt);
