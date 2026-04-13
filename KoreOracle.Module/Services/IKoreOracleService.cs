namespace KoreOracle.Module.Services;

public interface IKoreOracleService
{
    // Price Feed Operations
    Task<PriceFeedResult> GetPriceFeedAsync(string assetPair, CancellationToken cancellationToken = default);
    Task<PriceFeedResult> GetMultiplePriceFeedsAsync(string[] assetPairs, CancellationToken cancellationToken = default);
    Task<PriceFeedResult> GetHistoricalPriceAsync(string assetPair, DateTime timestamp, CancellationToken cancellationToken = default);
    
    // Exchange Rate Operations
    Task<ExchangeRateResult> GetExchangeRateAsync(string fromCurrency, string toCurrency, CancellationToken cancellationToken = default);
    Task<ExchangeRateResult> GetCrossRateAsync(string baseCurrency, string[] targetCurrencies, CancellationToken cancellationToken = default);
    
    // Market Data Operations
    Task<MarketDataResult> GetMarketDataAsync(string symbol, CancellationToken cancellationToken = default);
    Task<MarketDataResult> GetMarketSummaryAsync(string[] symbols, CancellationToken cancellationToken = default);
    
    // Blockchain Data Operations
    Task<BlockchainDataResult> GetBlockchainDataAsync(string network, string dataType, CancellationToken cancellationToken = default);
    Task<BlockchainDataResult> GetGasPriceAsync(string network, CancellationToken cancellationToken = default);
    
    // Verification Operations
    Task<VerificationResult> VerifyDataIntegrityAsync(string dataId, string expectedHash, CancellationToken cancellationToken = default);
    Task<VerificationResult> GetDataProvenanceAsync(string dataId, CancellationToken cancellationToken = default);
    
    // Health
    Task<HealthCheckResult> GetHealthAsync();

    // UETR Search — compulsory across all Kore services
    Task<UetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);
}

// UETR Search Result
public record UetrSearchResult(
    bool Success,
    string Uetr,
    string? KoreId,
    string? CoreStatus,
    string? KoreStatus,
    decimal? Amount,
    string? Currency,
    string? BeneficiaryName,
    string? BeneficiaryAccount,
    string? SenderBic,
    string? BeneficiaryBic,
    string Source,
    DateTime Timestamp,
    Dictionary<string, object> AdditionalData
);

// Response Models
public record PriceFeedResult(
    bool Success,
    string AssetPair,
    decimal Price,
    decimal Volume24h,
    decimal Change24h,
    double ChangePercent24h,
    string Source,
    DateTime Timestamp,
    Dictionary<string, decimal> AdditionalPrices
);

public record ExchangeRateResult(
    bool Success,
    string FromCurrency,
    string ToCurrency,
    decimal Rate,
    decimal InverseRate,
    string Source,
    DateTime Timestamp,
    Dictionary<string, decimal> CrossRates
);

public record MarketDataResult(
    bool Success,
    string Symbol,
    decimal Open,
    decimal High,
    decimal Low,
    decimal Close,
    decimal Volume,
    decimal MarketCap,
    decimal CirculatingSupply,
    string Source,
    DateTime Timestamp
);

public record BlockchainDataResult(
    bool Success,
    string Network,
    string DataType,
    decimal Value,
    string Unit,
    long BlockNumber,
    string Source,
    DateTime Timestamp,
    Dictionary<string, object> AdditionalData
);

public record VerificationResult(
    bool Success,
    string DataId,
    bool IsValid,
    string ActualHash,
    string ExpectedHash,
    string[] Sources,
    DateTime VerifiedAt,
    Dictionary<string, object> ProvenanceData
);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);
