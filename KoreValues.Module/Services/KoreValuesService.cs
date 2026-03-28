using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreValues.Module.Services;

public class KoreValuesService : IKoreValuesService
{
    private static readonly JsonSerializerOptions CamelCaseOptions = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
    private readonly ILogger<KoreValuesService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _fabricApiEndpoint;
    private readonly string? _lickHmacKey;

    public KoreValuesService(
        ILogger<KoreValuesService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _fabricApiEndpoint = configuration["Fabric:DataApiEndpoint"]
            ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/fabric";
        _lickHmacKey = configuration["Fabric:LickHmacKey"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
    }

    private string GenerateLickSignature(string body, string timestamp)
    {
        if (string.IsNullOrEmpty(_lickHmacKey))
            throw new InvalidOperationException("KORE_LICK_HMAC_KEY not configured for Fabric.Data API access");
        var canonical = body + "\n" + timestamp;
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_lickHmacKey));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonical));
        return BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
    }

    private async Task<JsonElement> FabricPostAsync(string endpoint, object payload)
    {
        var client = _httpClientFactory.CreateClient();
        client.Timeout = TimeSpan.FromSeconds(30);
        var body = JsonSerializer.Serialize(payload, CamelCaseOptions);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
        var signature = GenerateLickSignature(body, timestamp);

        using var request = new HttpRequestMessage(HttpMethod.Post, $"{_fabricApiEndpoint}/{endpoint}")
        {
            Content = new StringContent(body, Encoding.UTF8, "application/json")
        };
        request.Headers.Add("x-lick-ts", timestamp);
        request.Headers.Add("x-lick-sig", signature);
        request.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());

        using var response = await client.SendAsync(request);
        var content = await response.Content.ReadAsStringAsync();

        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("Fabric.Data API call failed: {Endpoint} - {StatusCode} - {Error}", endpoint, response.StatusCode, content);
            throw new InvalidOperationException($"Fabric.Data API call to {endpoint} failed: {response.StatusCode} - {content}");
        }

        return JsonSerializer.Deserialize<JsonElement>(content);
    }

    private async Task<JsonElement> FabricGetAsync(string endpoint)
    {
        var client = _httpClientFactory.CreateClient();
        client.Timeout = TimeSpan.FromSeconds(30);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
        var signature = GenerateLickSignature("", timestamp);

        using var request = new HttpRequestMessage(HttpMethod.Get, $"{_fabricApiEndpoint}/{endpoint}");
        request.Headers.Add("x-lick-ts", timestamp);
        request.Headers.Add("x-lick-sig", signature);
        request.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());

        using var response = await client.SendAsync(request);
        var content = await response.Content.ReadAsStringAsync();

        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("Fabric.Data API GET failed: {Endpoint} - {StatusCode} - {Error}", endpoint, response.StatusCode, content);
            throw new InvalidOperationException($"Fabric.Data API GET {endpoint} failed: {response.StatusCode} - {content}");
        }

        return JsonSerializer.Deserialize<JsonElement>(content);
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "77777.7.7", DateTime.UtcNow, 0, 0));

    public async Task<Value> CreateValueAsync(CreateValueRequest request)
    {
        _logger.LogInformation("Creating value: {Name}, Type: {Type}, Amount: {Amount} {Currency}", request.Name, request.Type, request.Amount, request.Currency);
        var result = await FabricPostAsync("values/create", new
        {
            name = request.Name, type = request.Type, amount = request.Amount, currency = request.Currency, metadata = request.Metadata
        });
        var valueId = result.GetProperty("valueId").GetString()!;
        await _auditTrail.LogAsync("ValueCreated", $"Value {valueId} created: {request.Name}");
        return new Value(valueId, request.Name, request.Type, request.Amount, request.Currency, DateTime.UtcNow, DateTime.UtcNow, request.Metadata);
    }

    public async Task<Value> GetValueAsync(string valueId)
    {
        _logger.LogInformation("Getting value: {ValueId}", valueId);
        var result = await FabricGetAsync($"values/{valueId}");
        return new Value(
            result.GetProperty("valueId").GetString()!, result.GetProperty("name").GetString()!, result.GetProperty("type").GetString()!,
            result.GetProperty("amount").GetDecimal(), result.GetProperty("currency").GetString()!,
            result.TryGetProperty("createdAt", out var ca) ? ca.GetDateTime() : DateTime.UtcNow,
            result.TryGetProperty("lastUpdated", out var lu) ? lu.GetDateTime() : DateTime.UtcNow, null);
    }

    public async Task<IEnumerable<Value>> ListValuesAsync(ValueQuery query)
    {
        _logger.LogInformation("Listing values: Type={Type}, Currency={Currency}", query.Type, query.Currency);
        var result = await FabricPostAsync("values/list", new { type = query.Type, currency = query.Currency, minAmount = query.MinAmount, maxAmount = query.MaxAmount, limit = query.Limit });
        var values = new List<Value>();
        if (result.TryGetProperty("values", out var arr) && arr.ValueKind == JsonValueKind.Array)
        {
            foreach (var v in arr.EnumerateArray())
                values.Add(new Value(v.GetProperty("valueId").GetString()!, v.GetProperty("name").GetString()!, v.GetProperty("type").GetString()!,
                    v.GetProperty("amount").GetDecimal(), v.GetProperty("currency").GetString()!,
                    v.TryGetProperty("createdAt", out var ca2) ? ca2.GetDateTime() : DateTime.UtcNow,
                    v.TryGetProperty("lastUpdated", out var lu2) ? lu2.GetDateTime() : DateTime.UtcNow, null));
        }
        return values;
    }

    public async Task<bool> UpdateValueAsync(string valueId, ValueUpdate update)
    {
        _logger.LogInformation("Updating value: {ValueId}", valueId);
        await FabricPostAsync($"values/{valueId}/update", new { name = update.Name, amount = update.Amount, currency = update.Currency, metadata = update.Metadata });
        await _auditTrail.LogAsync("ValueUpdated", $"Value {valueId} updated");
        return true;
    }

    public async Task<bool> DeleteValueAsync(string valueId)
    {
        _logger.LogInformation("Deleting value: {ValueId}", valueId);
        await FabricPostAsync($"values/{valueId}/delete", new { valueId });
        await _auditTrail.LogAsync("ValueDeleted", $"Value {valueId} deleted");
        return true;
    }

    public async Task<ValueHistory> GetValueHistoryAsync(string valueId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting value history: {ValueId} from {From} to {To}", valueId, from, to);
        var result = await FabricPostAsync($"values/{valueId}/history", new { from = from.ToString("O"), to = to.ToString("O") });
        var snapshots = new List<ValueSnapshot>();
        if (result.TryGetProperty("snapshots", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var s in arr.EnumerateArray())
                snapshots.Add(new ValueSnapshot(s.GetProperty("amount").GetDecimal(), s.GetProperty("currency").GetString()!, s.GetProperty("timestamp").GetDateTime()));
        return new ValueHistory(valueId, snapshots, from, to);
    }

    public async Task<Valuation> GetValuationAsync(string assetId, string currency)
    {
        _logger.LogInformation("Getting valuation: {AssetId} in {Currency}", assetId, currency);
        var result = await FabricGetAsync($"valuations/{assetId}?currency={currency}");
        return new Valuation(assetId, result.TryGetProperty("assetType", out var at) ? at.GetString()! : "Unknown",
            result.GetProperty("value").GetDecimal(), currency, DateTime.UtcNow,
            result.TryGetProperty("source", out var src) ? src.GetString()! : "Fabric.Data");
    }

    public async Task<IEnumerable<Valuation>> GetBatchValuationsAsync(IEnumerable<string> assetIds, string currency)
    {
        _logger.LogInformation("Getting batch valuations for {Count} assets in {Currency}", assetIds.Count(), currency);
        var result = await FabricPostAsync("valuations/batch", new { assetIds, currency });
        var valuations = new List<Valuation>();
        if (result.TryGetProperty("valuations", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var v in arr.EnumerateArray())
                valuations.Add(new Valuation(v.GetProperty("assetId").GetString()!, v.TryGetProperty("assetType", out var at2) ? at2.GetString()! : "Unknown",
                    v.GetProperty("value").GetDecimal(), currency, DateTime.UtcNow, "Fabric.Data"));
        return valuations;
    }

    public async Task<bool> RecordValuationAsync(ValuationRecord record)
    {
        _logger.LogInformation("Recording valuation: {AssetId} = {Value} {Currency}", record.AssetId, record.Value, record.Currency);
        await FabricPostAsync("valuations/record", new { record.AssetId, record.AssetType, record.Value, record.Currency, record.Source });
        await _auditTrail.LogAsync("ValuationRecorded", $"Valuation recorded for {record.AssetId}: {record.Value} {record.Currency}");
        return true;
    }

    public async Task<ValuationTrend> GetValuationTrendAsync(string assetId, string currency, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting valuation trend: {AssetId} in {Currency}", assetId, currency);
        var result = await FabricPostAsync($"valuations/{assetId}/trend", new { currency, from = from.ToString("O"), to = to.ToString("O") });
        var points = new List<ValuationPoint>();
        if (result.TryGetProperty("points", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var p in arr.EnumerateArray())
                points.Add(new ValuationPoint(p.GetProperty("value").GetDecimal(), p.GetProperty("timestamp").GetDateTime()));
        return new ValuationTrend(assetId, currency, points, result.TryGetProperty("changePercent", out var cp) ? cp.GetDecimal() : 0m, from, to);
    }

    public async Task<ExchangeRate> GetExchangeRateAsync(string fromCurrency, string toCurrency)
    {
        _logger.LogInformation("Getting exchange rate: {From}/{To}", fromCurrency, toCurrency);
        var result = await FabricGetAsync($"fx/rate?from={fromCurrency}&to={toCurrency}");
        return new ExchangeRate(fromCurrency, toCurrency, result.GetProperty("rate").GetDecimal(), DateTime.UtcNow,
            result.TryGetProperty("source", out var src) ? src.GetString()! : "Fabric.Data");
    }

    public async Task<IEnumerable<ExchangeRate>> GetAllExchangeRatesAsync(string baseCurrency)
    {
        _logger.LogInformation("Getting all exchange rates for base: {BaseCurrency}", baseCurrency);
        var result = await FabricGetAsync($"fx/rates?base={baseCurrency}");
        var rates = new List<ExchangeRate>();
        if (result.TryGetProperty("rates", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var r in arr.EnumerateArray())
                rates.Add(new ExchangeRate(baseCurrency, r.GetProperty("currency").GetString()!, r.GetProperty("rate").GetDecimal(), DateTime.UtcNow, "Fabric.Data"));
        return rates;
    }

    public async Task<bool> UpdateExchangeRateAsync(ExchangeRateUpdate update)
    {
        _logger.LogInformation("Updating exchange rate: {From}/{To} = {Rate}", update.FromCurrency, update.ToCurrency, update.Rate);
        await FabricPostAsync("fx/rate/update", new { update.FromCurrency, update.ToCurrency, update.Rate, update.Source });
        await _auditTrail.LogAsync("ExchangeRateUpdated", $"FX rate updated: {update.FromCurrency}/{update.ToCurrency} = {update.Rate}");
        return true;
    }

    public async Task<ExchangeRateHistory> GetExchangeRateHistoryAsync(string fromCurrency, string toCurrency, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting FX history: {From}/{To}", fromCurrency, toCurrency);
        var result = await FabricPostAsync("fx/rate/history", new { fromCurrency, toCurrency, from = from.ToString("O"), to = to.ToString("O") });
        var points = new List<ExchangeRatePoint>();
        if (result.TryGetProperty("points", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var p in arr.EnumerateArray())
                points.Add(new ExchangeRatePoint(p.GetProperty("rate").GetDecimal(), p.GetProperty("timestamp").GetDateTime()));
        return new ExchangeRateHistory(fromCurrency, toCurrency, points, from, to);
    }

    public async Task<PriceFeed> GetPriceFeedAsync(string feedId)
    {
        _logger.LogInformation("Getting price feed: {FeedId}", feedId);
        var result = await FabricGetAsync($"pricefeeds/{feedId}");
        return new PriceFeed(feedId, result.GetProperty("name").GetString()!, result.GetProperty("provider").GetString()!,
            result.GetProperty("assetType").GetString()!, result.TryGetProperty("isEnabled", out var ie) && ie.GetBoolean(),
            result.TryGetProperty("lastUpdate", out var lu) ? lu.GetDateTime() : DateTime.UtcNow);
    }

    public async Task<IEnumerable<PriceFeed>> ListPriceFeedsAsync()
    {
        _logger.LogInformation("Listing price feeds");
        var result = await FabricGetAsync("pricefeeds");
        var feeds = new List<PriceFeed>();
        if (result.TryGetProperty("feeds", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var f in arr.EnumerateArray())
                feeds.Add(new PriceFeed(f.GetProperty("feedId").GetString()!, f.GetProperty("name").GetString()!, f.GetProperty("provider").GetString()!,
                    f.GetProperty("assetType").GetString()!, f.TryGetProperty("isEnabled", out var ie2) && ie2.GetBoolean(),
                    f.TryGetProperty("lastUpdate", out var lu2) ? lu2.GetDateTime() : DateTime.UtcNow));
        return feeds;
    }

    public async Task<bool> ConfigurePriceFeedAsync(PriceFeedConfig config)
    {
        _logger.LogInformation("Configuring price feed: {FeedId}", config.FeedId);
        await FabricPostAsync("pricefeeds/configure", new { config.FeedId, config.Name, config.Provider, config.AssetType, updateIntervalSeconds = (int)config.UpdateInterval.TotalSeconds });
        await _auditTrail.LogAsync("PriceFeedConfigured", $"Price feed {config.FeedId} configured");
        return true;
    }

    public async Task<bool> EnablePriceFeedAsync(string feedId)
    {
        _logger.LogInformation("Enabling price feed: {FeedId}", feedId);
        await FabricPostAsync($"pricefeeds/{feedId}/enable", new { feedId });
        return true;
    }

    public async Task<bool> DisablePriceFeedAsync(string feedId)
    {
        _logger.LogInformation("Disabling price feed: {FeedId}", feedId);
        await FabricPostAsync($"pricefeeds/{feedId}/disable", new { feedId });
        return true;
    }

    public async Task<PriceFeedStatus> GetPriceFeedStatusAsync(string feedId)
    {
        _logger.LogInformation("Getting price feed status: {FeedId}", feedId);
        var result = await FabricGetAsync($"pricefeeds/{feedId}/status");
        return new PriceFeedStatus(feedId, result.TryGetProperty("isConnected", out var ic) && ic.GetBoolean(),
            result.TryGetProperty("lastUpdate", out var lu) ? lu.GetDateTime() : DateTime.UtcNow,
            result.TryGetProperty("updateCount", out var uc) ? uc.GetInt32() : 0,
            result.TryGetProperty("lastError", out var le) ? le.GetString() : null);
    }

    public async Task<PortfolioValuation> GetPortfolioValuationAsync(string portfolioId, string currency)
    {
        _logger.LogInformation("Getting portfolio valuation: {PortfolioId} in {Currency}", portfolioId, currency);
        var result = await FabricGetAsync($"portfolios/{portfolioId}/valuation?currency={currency}");
        return new PortfolioValuation(portfolioId, result.GetProperty("totalValue").GetDecimal(), currency,
            result.TryGetProperty("assetCount", out var ac) ? ac.GetInt32() : 0, DateTime.UtcNow);
    }

    public async Task<IEnumerable<AssetValuation>> GetPortfolioBreakdownAsync(string portfolioId, string currency)
    {
        _logger.LogInformation("Getting portfolio breakdown: {PortfolioId} in {Currency}", portfolioId, currency);
        var result = await FabricGetAsync($"portfolios/{portfolioId}/breakdown?currency={currency}");
        var assets = new List<AssetValuation>();
        if (result.TryGetProperty("assets", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var a in arr.EnumerateArray())
                assets.Add(new AssetValuation(a.GetProperty("assetId").GetString()!, a.GetProperty("assetName").GetString()!,
                    a.GetProperty("assetType").GetString()!, a.GetProperty("quantity").GetDecimal(), a.GetProperty("unitPrice").GetDecimal(),
                    a.GetProperty("totalValue").GetDecimal(), currency, a.TryGetProperty("allocationPercent", out var ap) ? ap.GetDecimal() : 0m));
        return assets;
    }

    public async Task<PortfolioPerformance> GetPortfolioPerformanceAsync(string portfolioId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting portfolio performance: {PortfolioId}", portfolioId);
        var result = await FabricPostAsync($"portfolios/{portfolioId}/performance", new { from = from.ToString("O"), to = to.ToString("O") });
        return new PortfolioPerformance(portfolioId, result.GetProperty("startValue").GetDecimal(), result.GetProperty("endValue").GetDecimal(),
            result.GetProperty("changeAmount").GetDecimal(), result.GetProperty("changePercent").GetDecimal(), from, to);
    }

    public async Task<MarketData> GetMarketDataAsync(string symbol)
    {
        _logger.LogInformation("Getting market data: {Symbol}", symbol);
        var result = await FabricGetAsync($"market/{symbol}");
        return new MarketData(symbol, result.GetProperty("price").GetDecimal(),
            result.TryGetProperty("change24h", out var c) ? c.GetDecimal() : 0m,
            result.TryGetProperty("changePercent24h", out var cp) ? cp.GetDecimal() : 0m,
            result.TryGetProperty("volume24h", out var v) ? v.GetDecimal() : 0m,
            result.TryGetProperty("marketCap", out var mc) ? mc.GetDecimal() : 0m, DateTime.UtcNow);
    }

    public async Task<IEnumerable<MarketData>> GetMarketDataBatchAsync(IEnumerable<string> symbols)
    {
        _logger.LogInformation("Getting batch market data for {Count} symbols", symbols.Count());
        var result = await FabricPostAsync("market/batch", new { symbols });
        var data = new List<MarketData>();
        if (result.TryGetProperty("data", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var d in arr.EnumerateArray())
                data.Add(new MarketData(d.GetProperty("symbol").GetString()!, d.GetProperty("price").GetDecimal(),
                    d.TryGetProperty("change24h", out var c2) ? c2.GetDecimal() : 0m, d.TryGetProperty("changePercent24h", out var cp2) ? cp2.GetDecimal() : 0m,
                    d.TryGetProperty("volume24h", out var v2) ? v2.GetDecimal() : 0m, d.TryGetProperty("marketCap", out var mc2) ? mc2.GetDecimal() : 0m, DateTime.UtcNow));
        return data;
    }

    public async Task<bool> SubscribeToMarketDataAsync(string symbol, MarketDataCallback callback)
    {
        if (callback == null) throw new ArgumentNullException(nameof(callback));

        _logger.LogInformation("Subscribing to market data: {Symbol}", symbol);
        await FabricPostAsync("market/subscribe", new { symbol });
        _logger.LogWarning(
            "MarketDataCallback for {Symbol} registered server-side only; real-time push requires WebSocket/SSE listener. " +
            "The provided callback will NOT be invoked until a WebSocket/SSE listener is implemented to receive push updates from Fabric.Data.",
            symbol);
        throw new NotSupportedException(
            $"SubscribeToMarketDataAsync for '{symbol}' registered a server-side subscription, but the callback cannot be " +
            "delivered because real-time push (WebSocket/SSE) is not yet implemented. Callers relying on the callback for " +
            "real-time market data updates will not receive any data.");
    }

    public async Task<bool> UnsubscribeFromMarketDataAsync(string symbol)
    {
        _logger.LogInformation("Unsubscribing from market data: {Symbol}", symbol);
        await FabricPostAsync("market/unsubscribe", new { symbol });
        return true;
    }
}
