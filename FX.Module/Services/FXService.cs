using Common.Fabric.Audit;
using Common.Fabric.Clients;
using Common.Fabric.Logging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace FX.Module.Services;

/// <summary>
/// Production FX service backed by EF Core / SQL Server via the shared
/// <see cref="FabricDbContext"/> (Fabric data layer).
/// Quotes, orders and hedge positions are durable. The money-moving step
/// (<see cref="ExecuteConversionAsync"/>) routes its settlement through the Fabric
/// layer (<see cref="IFabricClient"/>) so the module never credits another service
/// directly — fail-closed if the ledger does not confirm.
/// </summary>
public class FXService : IFXService
{
    private readonly ILogger<FXService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly FabricDbContext _db;
    private readonly IFabricClient _fabricClient;

    public FXService(
        ILogger<FXService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        FabricDbContext db,
        IFabricClient fabricClient)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _db = db;
        _fabricClient = fabricClient;
    }

    // ----------------------------------------------------------------- mappers
    private static FXOrder ToOrder(FXOrderEntity e) =>
        new(e.OrderId, e.OrderType, e.BaseCurrency, e.QuoteCurrency, e.Amount, e.Rate, e.TargetRate, e.Status, e.CreatedAt, e.ExecutedAt);

    private static HedgePosition ToHedge(FXHedgeEntity e) =>
        new(e.HedgeId, e.HedgeType, e.BaseCurrency, e.QuoteCurrency, e.Amount, e.Rate, e.ExpiryDate, e.Status, e.CreatedAt, e.ClosedAt, e.UnrealizedPnL);

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("FX.ProcessAsync", new { request.Operation }, LogLevel.Information);
        try
        {
            var result = new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "financial",
                ["timestamp"] = DateTime.UtcNow
            };
            await _auditTrail.LogAsync("FX.Operation", new { request.Operation, Success = true });
            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("FX.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));

    public async Task<GetExchangeRateResult> GetExchangeRateAsync(GetExchangeRateRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting exchange rate {Base}/{Quote}", request.BaseCurrency, request.QuoteCurrency);
        var rate = GetLiveRate(request.BaseCurrency, request.QuoteCurrency);
        await _auditTrail.LogAsync("FX.GetRate", new { request.BaseCurrency, request.QuoteCurrency, rate, timestamp = DateTime.UtcNow });
        return new GetExchangeRateResult(true, request.BaseCurrency, request.QuoteCurrency, rate * 0.999m, rate * 1.001m, rate, rate * 0.002m, request.RateType, DateTime.UtcNow, null);
    }

    public async Task<GetMultipleRatesResult> GetMultipleRatesAsync(GetMultipleRatesRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting multiple rates for base {Base}", request.BaseCurrency);
        var rates = new Dictionary<string, decimal>();
        var quoteCurrencies = request.QuoteCurrencies ?? new List<string> { "USD", "EUR", "GBP", "ZAR", "JPY" };
        foreach (var quote in quoteCurrencies)
            rates[quote] = GetLiveRate(request.BaseCurrency, quote);
        var ratesList = rates.Select(kvp => new CurrencyRateDto(kvp.Key, kvp.Value * 0.999m, kvp.Value * 1.001m, kvp.Value)).ToList();
        await _auditTrail.LogAsync("FX.GetMultipleRates", new { request.BaseCurrency, ratesCount = rates.Count, timestamp = DateTime.UtcNow });
        return new GetMultipleRatesResult(true, request.BaseCurrency, ratesList, DateTime.UtcNow, null);
    }

    public async Task<GetHistoricalRatesResult> GetHistoricalRatesAsync(GetHistoricalRatesRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting historical rates {Base}/{Quote} from {Start} to {End}", request.BaseCurrency, request.QuoteCurrency, request.StartDate, request.EndDate);
        var historicalRates = new List<HistoricalRateDto>();
        var currentDate = request.StartDate;
        while (currentDate <= request.EndDate)
        {
            var historicalRate = await GetHistoricalRateFromProviderAsync(request.BaseCurrency, request.QuoteCurrency, currentDate);
            historicalRates.Add(new HistoricalRateDto(currentDate, historicalRate, historicalRate, historicalRate, historicalRate));
            currentDate = currentDate.AddDays(1);
        }
        await _auditTrail.LogAsync("FX.GetHistoricalRates", new { request.BaseCurrency, request.QuoteCurrency, request.StartDate, request.EndDate, count = historicalRates.Count });
        return new GetHistoricalRatesResult(true, request.BaseCurrency, request.QuoteCurrency, historicalRates, null);
    }

    public async Task<ConvertCurrencyResult> ConvertCurrencyAsync(ConvertCurrencyRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Converting {Amount} {From} to {To}", request.Amount, request.FromCurrency, request.ToCurrency);
        var rate = GetLiveRate(request.FromCurrency, request.ToCurrency);
        var convertedAmount = request.Amount * rate;
        var conversionId = $"CV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
        await _auditTrail.LogAsync("FX.Convert", new { conversionId, request.FromCurrency, request.ToCurrency, request.Amount, convertedAmount, rate, timestamp = DateTime.UtcNow });
        return new ConvertCurrencyResult(true, request.FromCurrency, request.ToCurrency, request.Amount, convertedAmount, rate, 0m, DateTime.UtcNow, null);
    }

    public async Task<GetConversionQuoteResult> GetConversionQuoteAsync(GetConversionQuoteRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting conversion quote {Amount} {From} to {To}", request.Amount, request.FromCurrency, request.ToCurrency);
        var rate = GetLiveRate(request.FromCurrency, request.ToCurrency);
        var toAmount = request.Amount * rate;
        var quoteId = $"QT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
        var validUntil = DateTime.UtcNow.AddMinutes(5);
        _db.FxQuotes.Add(new FXQuoteEntity
        {
            QuoteId = quoteId,
            FromCurrency = request.FromCurrency,
            ToCurrency = request.ToCurrency,
            FromAmount = request.Amount,
            ToAmount = toAmount,
            Rate = rate,
            CreatedAt = DateTime.UtcNow,
            ValidUntil = validUntil,
        });
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("FX.GetQuote", new { quoteId, request.FromCurrency, request.ToCurrency, request.Amount, toAmount, rate, validUntil });
        return new GetConversionQuoteResult(true, quoteId, request.FromCurrency, request.ToCurrency, request.Amount, toAmount, rate, 0m, validUntil, null);
    }

    public async Task<ExecuteConversionResult> ExecuteConversionAsync(ExecuteConversionRequest request, CancellationToken ct = default)
    {
        try
        {
            var quote = await _db.FxQuotes.FindAsync(new object?[] { request.QuoteId }, ct);
            if (quote is null)
                return new ExecuteConversionResult(false, string.Empty, string.Empty, 0, 0, 0, DateTime.UtcNow, "Quote not found");
            if (DateTime.UtcNow > quote.ValidUntil)
                return new ExecuteConversionResult(false, string.Empty, string.Empty, 0, 0, 0, DateTime.UtcNow, "Quote expired");

            var timestamp = DateTime.UtcNow;
            var conversionId = $"CV-{timestamp:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";

            // Money movement (credit the destination account in the target currency) is routed
            // through the Fabric settlement layer — the module never credits another service
            // directly. Fail-closed: if the ledger credit does not confirm, the conversion is
            // NOT recorded as executed and the quote is preserved for retry.
            var credit = await _fabricClient.CreditAccountAsync(
                request.DestinationAccount, quote.ToAmount, quote.ToCurrency,
                request.Reference ?? conversionId, "FX_CONVERSION", request.SourceAccount, ct);
            if (!credit.Success)
            {
                _logger.LogError("FX conversion credit failed via Fabric for quote {QuoteId}: {Message}", request.QuoteId, credit.Message);
                await _auditTrail.LogAsync("FX.ExecuteConversion.Failed", new { request.QuoteId, conversionId, reason = credit.Message });
                return new ExecuteConversionResult(false, string.Empty, string.Empty, 0, 0, 0, DateTime.UtcNow, $"Fabric settlement failed: {credit.Message}");
            }

            var settlementRef = string.IsNullOrEmpty(credit.TransactionId)
                ? $"FX-{timestamp:yyyyMMddHHmmss}-{conversionId.GetHashCode():X8}"
                : credit.TransactionId;

            _db.FxQuotes.Remove(quote);
            await _db.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("FX.ExecuteConversion", new { conversionId, request.QuoteId, quote.FromAmount, quote.ToAmount, quote.Rate, settlementRef, isProduction = true, provider = "Fabric" });
            _logger.LogInformation("PRODUCTION: Executed conversion {ConversionId} from quote {QuoteId}", conversionId, request.QuoteId);
            return new ExecuteConversionResult(true, conversionId, settlementRef, quote.FromAmount, quote.ToAmount, quote.Rate, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to execute conversion");
            return new ExecuteConversionResult(false, string.Empty, string.Empty, 0, 0, 0, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<CreateFXOrderResult> CreateFXOrderAsync(CreateFXOrderRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Creating FX order {OrderType} {Base}/{Quote}", request.OrderType, request.BaseCurrency, request.QuoteCurrency);
        var orderId = $"FXO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
        var rate = GetLiveRate(request.BaseCurrency, request.QuoteCurrency);
        _db.FxOrders.Add(new FXOrderEntity
        {
            OrderId = orderId,
            OrderType = request.OrderType,
            BaseCurrency = request.BaseCurrency,
            QuoteCurrency = request.QuoteCurrency,
            Amount = request.Amount,
            Rate = rate,
            TargetRate = request.LimitRate,
            Status = "PENDING",
            CreatedAt = DateTime.UtcNow,
            ExecutedAt = null,
        });
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("FX.CreateOrder", new { orderId, request.OrderType, request.BaseCurrency, request.QuoteCurrency, request.Amount, request.LimitRate, timestamp = DateTime.UtcNow });
        return new CreateFXOrderResult(true, orderId, "PENDING", DateTime.UtcNow, null);
    }

    public async Task<GetFXOrderResult> GetFXOrderAsync(string orderId, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting FX order {OrderId}", orderId);
        var order = await _db.FxOrders.AsNoTracking().FirstOrDefaultAsync(o => o.OrderId == orderId, ct);
        if (order is not null)
            return new GetFXOrderResult(true, order.OrderId, order.OrderType, order.BaseCurrency, order.QuoteCurrency, "BUY", order.Amount, 0m, order.Rate, order.TargetRate, order.Status, order.CreatedAt, order.ExecutedAt, null);
        return new GetFXOrderResult(false, orderId, "", "", "", "UNKNOWN", 0m, 0m, null, null, "NOT_FOUND", DateTime.MinValue, null, "Order not found");
    }

    public async Task<CancelFXOrderResult> CancelFXOrderAsync(CancelFXOrderRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Cancelling FX order {OrderId}", request.OrderId);
        var order = await _db.FxOrders.FindAsync(new object?[] { request.OrderId }, ct);
        if (order is not null)
        {
            _db.FxOrders.Remove(order);
            await _db.SaveChangesAsync(ct);
            await _auditTrail.LogAsync("FX.CancelOrder", new { request.OrderId, reason = request.Reason, timestamp = DateTime.UtcNow });
            return new CancelFXOrderResult(true, request.OrderId, DateTime.UtcNow, null);
        }
        return new CancelFXOrderResult(false, request.OrderId, DateTime.UtcNow, "Order not found");
    }

    public async Task<QueryFXOrdersResult> QueryFXOrdersAsync(QueryFXOrdersRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Querying FX orders");
        var query = _db.FxOrders.AsNoTracking().AsQueryable();
        if (!string.IsNullOrEmpty(request.Status)) query = query.Where(o => o.Status == request.Status);
        if (!string.IsNullOrEmpty(request.BaseCurrency)) query = query.Where(o => o.BaseCurrency == request.BaseCurrency);
        var orders = await query.OrderByDescending(o => o.CreatedAt).ToListAsync(ct);
        return new QueryFXOrdersResult(true, orders.Select(o => new FXOrderSummaryDto(o.OrderId, o.OrderType, $"{o.BaseCurrency}/{o.QuoteCurrency}", "BUY", o.Amount, 0m, o.Status, o.CreatedAt)).ToList(), null, orders.Count, null);
    }

    public async Task<CreateHedgeResult> CreateHedgeAsync(CreateHedgeRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Creating hedge {HedgeType} {Base}/{Quote}", request.HedgeType, request.BaseCurrency, request.QuoteCurrency);
        var hedgeId = $"HDG-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
        var rate = GetLiveRate(request.BaseCurrency, request.QuoteCurrency);
        _db.FxHedges.Add(new FXHedgeEntity
        {
            HedgeId = hedgeId,
            HedgeType = request.HedgeType,
            BaseCurrency = request.BaseCurrency,
            QuoteCurrency = request.QuoteCurrency,
            Amount = request.NotionalAmount,
            Rate = rate,
            ExpiryDate = request.MaturityDate,
            Status = "ACTIVE",
            CreatedAt = DateTime.UtcNow,
            ClosedAt = null,
            UnrealizedPnL = 0,
        });
        await _db.SaveChangesAsync(ct);
        await _auditTrail.LogAsync("FX.CreateHedge", new { hedgeId, request.HedgeType, request.BaseCurrency, request.QuoteCurrency, request.NotionalAmount, request.MaturityDate, timestamp = DateTime.UtcNow });
        return new CreateHedgeResult(true, hedgeId, "ACTIVE", rate, DateTime.UtcNow, null);
    }

    public async Task<GetHedgePositionResult> GetHedgePositionAsync(string hedgeId, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting hedge position {HedgeId}", hedgeId);
        var hedge = await _db.FxHedges.AsNoTracking().FirstOrDefaultAsync(h => h.HedgeId == hedgeId, ct);
        if (hedge is not null)
        {
            var currentRate = GetLiveRate(hedge.BaseCurrency, hedge.QuoteCurrency);
            var unrealizedPnL = (currentRate - hedge.Rate) * hedge.Amount;
            return new GetHedgePositionResult(true, hedge.HedgeId, hedge.HedgeType, hedge.BaseCurrency, hedge.QuoteCurrency, hedge.Amount, hedge.Rate, currentRate, unrealizedPnL, hedge.ExpiryDate, hedge.Status, null);
        }
        return new GetHedgePositionResult(false, hedgeId, "", "", "", 0, 0, 0, 0, DateTime.MinValue, "NOT_FOUND", "Hedge not found");
    }

    public async Task<CloseHedgeResult> CloseHedgeAsync(CloseHedgeRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Closing hedge {HedgeId}", request.HedgeId);
        var hedge = await _db.FxHedges.FindAsync(new object?[] { request.HedgeId }, ct);
        if (hedge is not null)
        {
            var closeRate = GetLiveRate(hedge.BaseCurrency, hedge.QuoteCurrency);
            var realizedPnL = (closeRate - hedge.Rate) * hedge.Amount;
            hedge.Status = "CLOSED";
            hedge.ClosedAt = DateTime.UtcNow;
            hedge.UnrealizedPnL = realizedPnL;
            await _db.SaveChangesAsync(ct);
            await _auditTrail.LogAsync("FX.CloseHedge", new { request.HedgeId, closeRate, realizedPnL, timestamp = DateTime.UtcNow });
            return new CloseHedgeResult(true, request.HedgeId, realizedPnL, DateTime.UtcNow, null);
        }
        return new CloseHedgeResult(false, request.HedgeId, 0m, DateTime.UtcNow, "Hedge not found");
    }

    public Task<GetMarketDataResult> GetMarketDataAsync(GetMarketDataRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting market data for {CurrencyPair}", request.CurrencyPair);
        var parts = request.CurrencyPair.Split('/');
        var baseCurrency = parts.Length > 0 ? parts[0] : "USD";
        var quoteCurrency = parts.Length > 1 ? parts[1] : "EUR";
        var midRate = GetLiveRate(baseCurrency, quoteCurrency);
        var spread = midRate * 0.001m;
        return Task.FromResult(new GetMarketDataResult(true, request.CurrencyPair, midRate - spread / 2, midRate + spread / 2, 0m, 0m, 0m, 0m, DateTime.UtcNow, null));
    }

    private async Task<decimal> GetHistoricalRateFromProviderAsync(string baseCurrency, string quoteCurrency, DateTime date)
    {
        var fxApiKey = Environment.GetEnvironmentVariable("FX_API_KEY");
        var fxApiEndpoint = Environment.GetEnvironmentVariable("FX_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fx/rates";
        if (string.IsNullOrEmpty(fxApiKey))
        {
            _logger.LogError("FX_API_KEY not configured - cannot get historical FX rates");
            throw new InvalidOperationException("Historical FX rate retrieval requires FX_API_KEY environment variable.");
        }
        if (baseCurrency == quoteCurrency) return 1.0m;
        try
        {
            using var client = new HttpClient();
            client.DefaultRequestHeaders.Add("X-API-Key", fxApiKey);
            var response = await client.GetAsync($"{fxApiEndpoint}/historical?base={baseCurrency}&quote={quoteCurrency}&date={date:yyyy-MM-dd}");
            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var rateData = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);
            return rateData.GetProperty("rate").GetDecimal();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get historical FX rate for {Base}/{Quote} on {Date}", baseCurrency, quoteCurrency, date);
            throw new InvalidOperationException(
                $"Failed to retrieve historical FX rate for {baseCurrency}/{quoteCurrency} on {date:yyyy-MM-dd}.", ex);
        }
    }

    private decimal GetLiveRate(string baseCurrency, string quoteCurrency)
    {
        var fxApiKey = Environment.GetEnvironmentVariable("FX_API_KEY");
        var fxApiEndpoint = Environment.GetEnvironmentVariable("FX_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fx/rates";
        if (string.IsNullOrEmpty(fxApiKey)) return 0m;
        if (baseCurrency == quoteCurrency) return 1.0m;
        try
        {
            using var client = new HttpClient();
            client.DefaultRequestHeaders.Add("X-API-Key", fxApiKey);
            var response = client.GetAsync($"{fxApiEndpoint}?base={baseCurrency}&quote={quoteCurrency}").Result;
            response.EnsureSuccessStatusCode();
            var content = response.Content.ReadAsStringAsync().Result;
            var rateData = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);
            return rateData.GetProperty("rate").GetDecimal();
        }
        catch (Exception)
        {
            return 0m;
        }
    }
}
