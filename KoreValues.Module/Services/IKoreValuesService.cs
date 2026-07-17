namespace KoreValues.Module.Services;

public interface IKoreValuesService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Value Management
    Task<Value> CreateValueAsync(CreateValueRequest request);
    Task<Value> GetValueAsync(string valueId);
    Task<IEnumerable<Value>> ListValuesAsync(ValueQuery query);
    Task<bool> UpdateValueAsync(string valueId, ValueUpdate update);
    Task<bool> DeleteValueAsync(string valueId);
    Task<ValueHistory> GetValueHistoryAsync(string valueId, DateTime from, DateTime to);
    
    // Valuation
    Task<Valuation> GetValuationAsync(string assetId, string currency);
    Task<IEnumerable<Valuation>> GetBatchValuationsAsync(IEnumerable<string> assetIds, string currency);
    Task<bool> RecordValuationAsync(ValuationRecord record);
    Task<ValuationTrend> GetValuationTrendAsync(string assetId, string currency, DateTime from, DateTime to);
    
    // Exchange Rates
    Task<ExchangeRate> GetExchangeRateAsync(string fromCurrency, string toCurrency);
    Task<IEnumerable<ExchangeRate>> GetAllExchangeRatesAsync(string baseCurrency);
    Task<bool> UpdateExchangeRateAsync(ExchangeRateUpdate update);
    Task<ExchangeRateHistory> GetExchangeRateHistoryAsync(string fromCurrency, string toCurrency, DateTime from, DateTime to);
    
    // Price Feeds
    Task<PriceFeed> GetPriceFeedAsync(string feedId);
    Task<IEnumerable<PriceFeed>> ListPriceFeedsAsync();
    Task<bool> ConfigurePriceFeedAsync(PriceFeedConfig config);
    Task<bool> EnablePriceFeedAsync(string feedId);
    Task<bool> DisablePriceFeedAsync(string feedId);
    Task<PriceFeedStatus> GetPriceFeedStatusAsync(string feedId);
    
    // Portfolio Valuation
    Task<PortfolioValuation> GetPortfolioValuationAsync(string portfolioId, string currency);
    Task<IEnumerable<AssetValuation>> GetPortfolioBreakdownAsync(string portfolioId, string currency);
    Task<PortfolioPerformance> GetPortfolioPerformanceAsync(string portfolioId, DateTime from, DateTime to);
    
    // Market Data
    Task<MarketData> GetMarketDataAsync(string symbol);
    Task<IEnumerable<MarketData>> GetMarketDataBatchAsync(IEnumerable<string> symbols);
    Task<bool> SubscribeToMarketDataAsync(string symbol, MarketDataCallback callback);
    Task<bool> UnsubscribeFromMarketDataAsync(string symbol);
}

// Value Types
public record CreateValueRequest(string Name, string Type, decimal Amount, string Currency, Dictionary<string, object>? Metadata = null);
public record Value(string ValueId, string Name, string Type, decimal Amount, string Currency, DateTime CreatedAt, DateTime LastUpdated, Dictionary<string, object>? Metadata);
public record ValueQuery(string? Type = null, string? Currency = null, decimal? MinAmount = null, decimal? MaxAmount = null, int Limit = 100);
public record ValueUpdate(string? Name = null, decimal? Amount = null, string? Currency = null, Dictionary<string, object>? Metadata = null);
public record ValueHistory(string ValueId, IEnumerable<ValueSnapshot> Snapshots, DateTime From, DateTime To);
public record ValueSnapshot(decimal Amount, string Currency, DateTime Timestamp);

// Valuation Types
public record Valuation(string AssetId, string AssetType, decimal Value, string Currency, DateTime Timestamp, string Source);
public record ValuationRecord(string AssetId, string AssetType, decimal Value, string Currency, string Source);
public record ValuationTrend(string AssetId, string Currency, IEnumerable<ValuationPoint> Points, decimal ChangePercent, DateTime From, DateTime To);
public record ValuationPoint(decimal Value, DateTime Timestamp);

// Exchange Rate Types
public record ExchangeRate(string FromCurrency, string ToCurrency, decimal Rate, DateTime Timestamp, string Source);
public record ExchangeRateUpdate(string FromCurrency, string ToCurrency, decimal Rate, string Source);
public record ExchangeRateHistory(string FromCurrency, string ToCurrency, IEnumerable<ExchangeRatePoint> Points, DateTime From, DateTime To);
public record ExchangeRatePoint(decimal Rate, DateTime Timestamp);

// Price Feed Types
public record PriceFeed(string FeedId, string Name, string Provider, string AssetType, bool IsEnabled, DateTime LastUpdate);
public record PriceFeedConfig(string FeedId, string Name, string Provider, string AssetType, TimeSpan UpdateInterval, Dictionary<string, string>? Credentials = null);
public record PriceFeedStatus(string FeedId, bool IsConnected, DateTime LastUpdate, int UpdateCount, string? LastError);

// Portfolio Types
public record PortfolioValuation(string PortfolioId, decimal TotalValue, string Currency, int AssetCount, DateTime Timestamp);
public record AssetValuation(string AssetId, string AssetName, string AssetType, decimal Quantity, decimal UnitPrice, decimal TotalValue, string Currency, decimal AllocationPercent);
public record PortfolioPerformance(string PortfolioId, decimal StartValue, decimal EndValue, decimal ChangeAmount, decimal ChangePercent, DateTime From, DateTime To);

// Market Data Types
public record MarketData(string Symbol, decimal Price, decimal Change24h, decimal ChangePercent24h, decimal Volume24h, decimal MarketCap, DateTime Timestamp);
public delegate Task MarketDataCallback(MarketData data);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int TrackedAssets, int ActiveFeeds);
