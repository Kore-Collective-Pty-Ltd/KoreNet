namespace ExchangeLiquidity.Module.Services;

/// <summary>
/// Exchange Liquidity service for USDT/BTC/ETH operations across Kraken and Bybit,
/// with tokenized liquidity management and order fulfillment capabilities.
/// Supports: USDT extraction from Kraken, ETH conversion, tokenized wallet conversion to coin,
/// liquidity tokenization and swapping, USDT/BTC order fulfillment.
/// </summary>
public interface IExchangeLiquidityService
{
    // Kraken Operations
    Task<ExchangeBalanceResult> GetKrakenBalanceAsync(string asset, CancellationToken ct = default);
    Task<OrderResult> PlaceKrakenOrderAsync(PlaceKrakenOrderRequest request, CancellationToken ct = default);
    Task<OrderStatusResult> GetKrakenOrderStatusAsync(string orderId, CancellationToken ct = default);
    Task<WithdrawalResult> WithdrawFromKrakenAsync(WithdrawRequest request, CancellationToken ct = default);
    Task<WithdrawalStatusResult> GetKrakenWithdrawalStatusAsync(string asset, string withdrawalReference, CancellationToken ct = default);
    Task<WithdrawalMethodsResult> GetKrakenWithdrawalMethodsAsync(string asset, string network, CancellationToken ct = default);
    Task<LedgerResult> GetKrakenLedgerAsync(string asset, string ledgerType, int limit, CancellationToken ct = default);

    // Bybit Operations
    Task<ExchangeBalanceResult> GetBybitBalanceAsync(string coin, string accountType, CancellationToken ct = default);
    Task<OrderResult> PlaceBybitOrderAsync(PlaceOrderRequest request, CancellationToken ct = default);
    Task<OrderStatusResult> GetBybitOrderStatusAsync(string orderId, string symbol, CancellationToken ct = default);

    // Tokenized Liquidity Operations
    Task<TokenizeResult> TokenizeLiquidityAsync(TokenizeLiquidityRequest request, CancellationToken ct = default);
    Task<SwapResult> SwapTokenizedLiquidityAsync(SwapTokenizedRequest request, CancellationToken ct = default);
    Task<ConversionResult> ConvertTokenizedWalletAsync(ConvertWalletRequest request, CancellationToken ct = default);

    // Order Fulfillment
    Task<FulfillmentResult> FulfillUsdtOrderAsync(FulfillUsdtRequest request, CancellationToken ct = default);
    Task<FulfillmentResult> FulfillBtcOrderAsync(FulfillBtcRequest request, CancellationToken ct = default);
    Task<FulfillmentResult> FulfillEthOrderAsync(FulfillEthRequest request, CancellationToken ct = default);

    // Rate & Analytics
    Task<ExchangeRatesResult> GetExchangeRatesAsync(string baseAsset, string quoteAsset, IEnumerable<string> exchanges, CancellationToken ct = default);
    Task<LiquidityStatusResult> GetLiquidityStatusAsync(string asset, CancellationToken ct = default);

    // Health
    Task<ExchangeHealthResult> GetHealthAsync(CancellationToken ct = default);
}

// === Kraken Types ===

public record ExchangeBalanceResult(
    bool Success,
    string Asset,
    decimal AvailableBalance,
    decimal LockedBalance,
    decimal TotalBalance,
    DateTime Timestamp,
    string? ErrorMessage);

public record WithdrawRequest(
    string Asset,
    decimal Amount,
    string DestinationAddress,
    string Network,
    string LickSignature,
    long LickTimestamp,
    string? WithdrawalKey = null);

public record PlaceKrakenOrderRequest(
    string BaseAsset,
    string QuoteAsset,
    string Side,
    string OrderType,
    decimal Volume,
    decimal? Price,
    string ClientOrderId,
    string LickSignature,
    long LickTimestamp);

public record WithdrawalResult(
    bool Success,
    string? WithdrawalId,
    string? TxHash,
    decimal AmountWithdrawn,
    decimal Fee,
    string Status,
    string? ErrorMessage);

public record WithdrawalStatusResult(
    bool Success,
    string WithdrawalReference,
    string Status,
    string? TxHash,
    decimal Amount,
    decimal Fee,
    DateTime UpdatedAt,
    string? ErrorMessage);

public record WithdrawalMethodInfo(
    string Asset,
    string Method,
    string Network,
    decimal MinimumAmount,
    decimal Fee,
    DateTime Timestamp);

public record WithdrawalMethodsResult(
    bool Success,
    IEnumerable<WithdrawalMethodInfo> Methods,
    string? SelectedMethod,
    string? ErrorMessage);

public record LedgerResult(
    bool Success,
    IEnumerable<LedgerEntry> Entries,
    int TotalCount,
    string? ErrorMessage);

public record LedgerEntry(
    string EntryId,
    string Asset,
    decimal Amount,
    decimal Fee,
    decimal Balance,
    string EntryType,
    DateTime Timestamp);

// === Bybit Types ===

public record PlaceOrderRequest(
    string Symbol,
    string Side,
    string OrderType,
    decimal Quantity,
    decimal Price,
    string TimeInForce,
    string LickSignature,
    long LickTimestamp);

public record OrderResult(
    bool Success,
    string? OrderId,
    string? OrderLinkId,
    string Status,
    decimal FilledQuantity,
    decimal AveragePrice,
    string? ErrorMessage);

public record OrderStatusResult(
    bool Success,
    string? OrderId,
    string Status,
    decimal FilledQuantity,
    decimal RemainingQuantity,
    decimal AveragePrice,
    DateTime UpdatedAt,
    string? ErrorMessage);

// === Tokenized Liquidity Types ===

public record TokenizeLiquidityRequest(
    string SourceAsset,
    decimal Amount,
    string TokenName,
    string VaultId,
    string LickSignature,
    long LickTimestamp);

public record TokenizeResult(
    bool Success,
    string? TokenId,
    string? TokenAddress,
    decimal AmountTokenized,
    string? TxHash,
    string? ErrorMessage);

public record SwapTokenizedRequest(
    string SourceTokenId,
    string SourceAsset,
    string TargetAsset,
    decimal Amount,
    decimal SlippageTolerance,
    string LickSignature,
    long LickTimestamp);

public record SwapResult(
    bool Success,
    string? SwapId,
    decimal AmountIn,
    decimal AmountOut,
    decimal EffectiveRate,
    string? TxHash,
    string? ErrorMessage);

public record ConvertWalletRequest(
    string WalletId,
    string SourceCoin,
    string TargetCoin,
    decimal Amount,
    string LickSignature,
    long LickTimestamp);

public record ConversionResult(
    bool Success,
    string? ConversionId,
    decimal AmountConverted,
    decimal TargetAmount,
    decimal EffectiveRate,
    string? TxHash,
    string? ErrorMessage);

// === Order Fulfillment Types ===

public record FulfillUsdtRequest(
    string OrderId,
    decimal Amount,
    string DestinationAddress,
    string Network,
    string SourceExchange,
    string LickSignature,
    long LickTimestamp);

public record FulfillBtcRequest(
    string OrderId,
    decimal Amount,
    string DestinationAddress,
    string SourceExchange,
    string Priority,
    string LickSignature,
    long LickTimestamp);

public record FulfillEthRequest(
    string OrderId,
    decimal Amount,
    string DestinationAddress,
    string Network,
    string SourceExchange,
    string LickSignature,
    long LickTimestamp);

public record FulfillmentResult(
    bool Success,
    string? FulfillmentId,
    decimal AmountFulfilled,
    string? TxHash,
    string SourceExchange,
    decimal Fee,
    string Status,
    int? ConfirmationsRequired,
    string? ErrorMessage);

// === Rate & Analytics Types ===

public record ExchangeRatesResult(
    bool Success,
    IEnumerable<ExchangeRateInfo> Rates,
    decimal BestBid,
    decimal BestAsk,
    string BestExchange,
    DateTime Timestamp);

public record ExchangeRateInfo(
    string Exchange,
    decimal Bid,
    decimal Ask,
    decimal Last,
    decimal Volume24h,
    DateTime Timestamp);

public record LiquidityStatusResult(
    bool Success,
    string Asset,
    decimal TotalAvailable,
    IEnumerable<ExchangeBalanceInfo> ExchangeBalances,
    decimal TokenizedLiquidity,
    DateTime Timestamp);

public record ExchangeBalanceInfo(
    string Exchange,
    decimal Available,
    decimal Locked);

// === Health Types ===

public record ExchangeHealthResult(
    bool IsHealthy,
    string Version,
    string Module,
    bool ProductionReady,
    DateTime Timestamp);
