namespace FX.Module.Services;

public interface IFXService
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();
    
    // Rate operations
    Task<GetExchangeRateResult> GetExchangeRateAsync(GetExchangeRateRequest request, CancellationToken ct = default);
    Task<GetMultipleRatesResult> GetMultipleRatesAsync(GetMultipleRatesRequest request, CancellationToken ct = default);
    Task<GetHistoricalRatesResult> GetHistoricalRatesAsync(GetHistoricalRatesRequest request, CancellationToken ct = default);
    
    // Conversion operations
    Task<ConvertCurrencyResult> ConvertCurrencyAsync(ConvertCurrencyRequest request, CancellationToken ct = default);
    Task<GetConversionQuoteResult> GetConversionQuoteAsync(GetConversionQuoteRequest request, CancellationToken ct = default);
    Task<ExecuteConversionResult> ExecuteConversionAsync(ExecuteConversionRequest request, CancellationToken ct = default);
    
    // FX order operations
    Task<CreateFXOrderResult> CreateFXOrderAsync(CreateFXOrderRequest request, CancellationToken ct = default);
    Task<GetFXOrderResult> GetFXOrderAsync(string orderId, CancellationToken ct = default);
    Task<CancelFXOrderResult> CancelFXOrderAsync(CancelFXOrderRequest request, CancellationToken ct = default);
    Task<QueryFXOrdersResult> QueryFXOrdersAsync(QueryFXOrdersRequest request, CancellationToken ct = default);
    
    // Hedging operations
    Task<CreateHedgeResult> CreateHedgeAsync(CreateHedgeRequest request, CancellationToken ct = default);
    Task<GetHedgePositionResult> GetHedgePositionAsync(string hedgeId, CancellationToken ct = default);
    Task<CloseHedgeResult> CloseHedgeAsync(CloseHedgeRequest request, CancellationToken ct = default);
    
    // Market data
    Task<GetMarketDataResult> GetMarketDataAsync(GetMarketDataRequest request, CancellationToken ct = default);
}

// Common records
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);

// Rate records
public record GetExchangeRateRequest(string BaseCurrency, string QuoteCurrency, string RateType);
public record GetExchangeRateResult(bool Success, string BaseCurrency, string QuoteCurrency, decimal BidRate, decimal AskRate, decimal MidRate, decimal Spread, string RateType, DateTime Timestamp, string? ErrorMessage);

public record GetMultipleRatesRequest(string BaseCurrency, List<string> QuoteCurrencies, string RateType);
public record GetMultipleRatesResult(bool Success, string BaseCurrency, List<CurrencyRateDto> Rates, DateTime Timestamp, string? ErrorMessage);
public record CurrencyRateDto(string QuoteCurrency, decimal BidRate, decimal AskRate, decimal MidRate);

public record GetHistoricalRatesRequest(string BaseCurrency, string QuoteCurrency, DateTime StartDate, DateTime EndDate, string Interval);
public record GetHistoricalRatesResult(bool Success, string BaseCurrency, string QuoteCurrency, List<HistoricalRateDto> Rates, string? ErrorMessage);
public record HistoricalRateDto(DateTime Date, decimal Open, decimal High, decimal Low, decimal Close);

// Conversion records
public record ConvertCurrencyRequest(string FromCurrency, string ToCurrency, decimal Amount, string RateType);
public record ConvertCurrencyResult(bool Success, string FromCurrency, string ToCurrency, decimal OriginalAmount, decimal ConvertedAmount, decimal ExchangeRate, decimal Fee, DateTime Timestamp, string? ErrorMessage);

public record GetConversionQuoteRequest(string FromCurrency, string ToCurrency, decimal Amount, DateTime? DeliveryDate);
public record GetConversionQuoteResult(bool Success, string QuoteId, string FromCurrency, string ToCurrency, decimal OriginalAmount, decimal ConvertedAmount, decimal ExchangeRate, decimal Fee, DateTime ValidUntil, string? ErrorMessage);

public record ExecuteConversionRequest(string QuoteId, string SourceAccount, string DestinationAccount, string Reference);
public record ExecuteConversionResult(bool Success, string ConversionId, string TransactionHash, decimal FromAmount, decimal ToAmount, decimal ExchangeRate, DateTime ExecutedAt, string? ErrorMessage);

// FX order records
public record CreateFXOrderRequest(string OrderType, string BaseCurrency, string QuoteCurrency, string Side, decimal Amount, decimal? LimitRate, string TimeInForce, DateTime? ExpiryDate, string AccountId);
public record CreateFXOrderResult(bool Success, string OrderId, string Status, DateTime CreatedAt, string? ErrorMessage);

public record GetFXOrderResult(bool Success, string OrderId, string OrderType, string BaseCurrency, string QuoteCurrency, string Side, decimal Amount, decimal FilledAmount, decimal? LimitRate, decimal? AverageRate, string Status, DateTime CreatedAt, DateTime? UpdatedAt, string? ErrorMessage);

public record CancelFXOrderRequest(string OrderId, string Reason);
public record CancelFXOrderResult(bool Success, string OrderId, DateTime CancelledAt, string? ErrorMessage);

public record QueryFXOrdersRequest(string? AccountId, string? Status, string? BaseCurrency, DateTime? StartDate, DateTime? EndDate, int PageSize, string? PageToken);
public record QueryFXOrdersResult(bool Success, List<FXOrderSummaryDto> Orders, string? NextPageToken, int TotalCount, string? ErrorMessage);
public record FXOrderSummaryDto(string OrderId, string OrderType, string CurrencyPair, string Side, decimal Amount, decimal FilledAmount, string Status, DateTime CreatedAt);

// Hedging records
public record CreateHedgeRequest(string HedgeType, string BaseCurrency, string QuoteCurrency, decimal NotionalAmount, decimal StrikeRate, DateTime MaturityDate, string AccountId);
public record CreateHedgeResult(bool Success, string HedgeId, string ContractId, decimal Premium, DateTime CreatedAt, string? ErrorMessage);

public record GetHedgePositionResult(bool Success, string HedgeId, string HedgeType, string BaseCurrency, string QuoteCurrency, decimal NotionalAmount, decimal StrikeRate, decimal CurrentRate, decimal MarkToMarket, DateTime MaturityDate, string Status, string? ErrorMessage);

public record CloseHedgeRequest(string HedgeId, string CloseReason);
public record CloseHedgeResult(bool Success, string HedgeId, decimal SettlementAmount, DateTime ClosedAt, string? ErrorMessage);

// Market data records
public record GetMarketDataRequest(string CurrencyPair, string DataType);
public record GetMarketDataResult(bool Success, string CurrencyPair, decimal Bid, decimal Ask, decimal High24h, decimal Low24h, decimal Volume24h, decimal Change24h, DateTime Timestamp, string? ErrorMessage);

public record ConversionQuote(string QuoteId, string FromCurrency, string ToCurrency, decimal FromAmount, decimal ToAmount, decimal Rate, DateTime CreatedAt, DateTime ValidUntil);
public record FXOrder(string OrderId, string OrderType, string BaseCurrency, string QuoteCurrency, decimal Amount, decimal Rate, decimal? TargetRate, string Status, DateTime CreatedAt, DateTime? ExecutedAt);
public record HedgePosition(string HedgeId, string HedgeType, string BaseCurrency, string QuoteCurrency, decimal Amount, decimal Rate, DateTime ExpiryDate, string Status, DateTime CreatedAt, DateTime? ClosedAt, decimal UnrealizedPnL);
