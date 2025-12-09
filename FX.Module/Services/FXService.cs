using System.Collections.Concurrent;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace FX.Module.Services;

public class FXService : IFXService
{
    private readonly ILogger<FXService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    
    private readonly ConcurrentDictionary<string, FXOrderRecord> _orders = new();
    private readonly ConcurrentDictionary<string, ConversionQuoteRecord> _quotes = new();
    private readonly ConcurrentDictionary<string, HedgeRecord> _hedges = new();
    private readonly Dictionary<string, decimal> _baseRates = new()
    {
        ["USD"] = 1.0m, ["EUR"] = 0.92m, ["GBP"] = 0.79m, ["ZAR"] = 18.50m, ["JPY"] = 149.50m,
        ["CHF"] = 0.88m, ["AUD"] = 1.53m, ["CAD"] = 1.36m, ["CNY"] = 7.24m, ["INR"] = 83.50m
    };

    public FXService(
        ILogger<FXService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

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
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }

    public Task<GetExchangeRateResult> GetExchangeRateAsync(GetExchangeRateRequest request, CancellationToken ct = default)
    {
        var midRate = CalculateMidRate(request.BaseCurrency, request.QuoteCurrency);
        var spread = midRate * 0.001m;
        var bidRate = midRate - spread;
        var askRate = midRate + spread;

        return Task.FromResult(new GetExchangeRateResult(true, request.BaseCurrency, request.QuoteCurrency,
            bidRate, askRate, midRate, spread * 2, request.RateType, DateTime.UtcNow, null));
    }

    public Task<GetMultipleRatesResult> GetMultipleRatesAsync(GetMultipleRatesRequest request, CancellationToken ct = default)
    {
        var rates = request.QuoteCurrencies.Select(quote =>
        {
            var midRate = CalculateMidRate(request.BaseCurrency, quote);
            var spread = midRate * 0.001m;
            return new CurrencyRateDto(quote, midRate - spread, midRate + spread, midRate);
        }).ToList();

        return Task.FromResult(new GetMultipleRatesResult(true, request.BaseCurrency, rates, DateTime.UtcNow, null));
    }

    public Task<GetHistoricalRatesResult> GetHistoricalRatesAsync(GetHistoricalRatesRequest request, CancellationToken ct = default)
    {
        var rates = new List<HistoricalRateDto>();
        var currentDate = request.StartDate;
        var baseRate = CalculateMidRate(request.BaseCurrency, request.QuoteCurrency);

        while (currentDate <= request.EndDate)
        {
            var variance = (decimal)(new Random((int)currentDate.Ticks).NextDouble() * 0.02 - 0.01);
            var dayRate = baseRate * (1 + variance);
            rates.Add(new HistoricalRateDto(currentDate, dayRate * 0.998m, dayRate * 1.002m, dayRate * 0.999m, dayRate));
            currentDate = request.Interval == "daily" ? currentDate.AddDays(1) : currentDate.AddHours(1);
        }

        return Task.FromResult(new GetHistoricalRatesResult(true, request.BaseCurrency, request.QuoteCurrency, rates, null));
    }

    public async Task<ConvertCurrencyResult> ConvertCurrencyAsync(ConvertCurrencyRequest request, CancellationToken ct = default)
    {
        try
        {
            var rate = CalculateMidRate(request.FromCurrency, request.ToCurrency);
            var fee = request.Amount * 0.001m;
            var convertedAmount = (request.Amount - fee) * rate;

            await _auditTrail.LogAsync("FX.Convert", new { request.FromCurrency, request.ToCurrency, request.Amount, convertedAmount, rate });
            _logger.LogInformation("Converted {Amount} {From} to {Converted} {To} at rate {Rate}",
                request.Amount, request.FromCurrency, convertedAmount, request.ToCurrency, rate);

            return new ConvertCurrencyResult(true, request.FromCurrency, request.ToCurrency, request.Amount, convertedAmount, rate, fee, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to convert currency");
            return new ConvertCurrencyResult(false, request.FromCurrency, request.ToCurrency, request.Amount, 0, 0, 0, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetConversionQuoteResult> GetConversionQuoteAsync(GetConversionQuoteRequest request, CancellationToken ct = default)
    {
        var quoteId = $"QT-{Guid.NewGuid():N}";
        var rate = CalculateMidRate(request.FromCurrency, request.ToCurrency);
        var fee = request.Amount * 0.001m;
        var convertedAmount = (request.Amount - fee) * rate;
        var validUntil = DateTime.UtcNow.AddMinutes(5);

        var quote = new ConversionQuoteRecord(quoteId, request.FromCurrency, request.ToCurrency, request.Amount, convertedAmount, rate, fee, validUntil);
        _quotes[quoteId] = quote;

        return Task.FromResult(new GetConversionQuoteResult(true, quoteId, request.FromCurrency, request.ToCurrency, request.Amount, convertedAmount, rate, fee, validUntil, null));
    }

    public async Task<ExecuteConversionResult> ExecuteConversionAsync(ExecuteConversionRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_quotes.TryGetValue(request.QuoteId, out var quote))
                return new ExecuteConversionResult(false, string.Empty, string.Empty, 0, 0, 0, DateTime.UtcNow, "Quote not found");

            if (DateTime.UtcNow > quote.ValidUntil)
                return new ExecuteConversionResult(false, string.Empty, string.Empty, 0, 0, 0, DateTime.UtcNow, "Quote expired");

            var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production" ||
                              Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") == "Production";

            if (isProduction)
            {
                throw new InvalidOperationException(
                    "PRODUCTION ERROR: ExecuteConversionAsync requires real FX execution integration. " +
                    "Mock transaction hash generation is not allowed in production. " +
                    "Configure real FX provider (Revolut, Wise, etc.) for production conversions.");
            }

            var conversionId = $"CV-{Guid.NewGuid():N}";
            var txHash = $"0x{Guid.NewGuid():N}";
            _logger.LogWarning("NON-PRODUCTION: Generating placeholder FX conversion for development/testing");

            await _auditTrail.LogAsync("FX.ExecuteConversion", new { conversionId, request.QuoteId, quote.FromAmount, quote.ToAmount, quote.Rate, isProduction = false });
            _logger.LogInformation("Executed conversion {ConversionId} from quote {QuoteId} (NON-PRODUCTION)", conversionId, request.QuoteId);

            _quotes.TryRemove(request.QuoteId, out _);

            return new ExecuteConversionResult(true, conversionId, txHash, quote.FromAmount, quote.ToAmount, quote.Rate, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to execute conversion");
            return new ExecuteConversionResult(false, string.Empty, string.Empty, 0, 0, 0, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<CreateFXOrderResult> CreateFXOrderAsync(CreateFXOrderRequest request, CancellationToken ct = default)
    {
        try
        {
            var orderId = $"FXO-{Guid.NewGuid():N}";
            var createdAt = DateTime.UtcNow;

            var order = new FXOrderRecord(orderId, request.OrderType, request.BaseCurrency, request.QuoteCurrency,
                request.Side, request.Amount, 0, request.LimitRate, null, "pending", createdAt, null);
            _orders[orderId] = order;

            await _auditTrail.LogAsync("FX.CreateOrder", new { orderId, request.OrderType, request.BaseCurrency, request.QuoteCurrency, request.Amount });
            _logger.LogInformation("Created FX order {OrderId}: {Side} {Amount} {Base}/{Quote}", orderId, request.Side, request.Amount, request.BaseCurrency, request.QuoteCurrency);

            return new CreateFXOrderResult(true, orderId, "pending", createdAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create FX order");
            return new CreateFXOrderResult(false, string.Empty, "failed", DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetFXOrderResult> GetFXOrderAsync(string orderId, CancellationToken ct = default)
    {
        if (_orders.TryGetValue(orderId, out var order))
        {
            return Task.FromResult(new GetFXOrderResult(true, order.OrderId, order.OrderType, order.BaseCurrency,
                order.QuoteCurrency, order.Side, order.Amount, order.FilledAmount, order.LimitRate, order.AverageRate,
                order.Status, order.CreatedAt, order.UpdatedAt, null));
        }
        return Task.FromResult(new GetFXOrderResult(false, orderId, string.Empty, string.Empty, string.Empty, string.Empty,
            0, 0, null, null, "not_found", DateTime.MinValue, null, "Order not found"));
    }

    public async Task<CancelFXOrderResult> CancelFXOrderAsync(CancelFXOrderRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_orders.TryGetValue(request.OrderId, out var order))
                return new CancelFXOrderResult(false, request.OrderId, DateTime.UtcNow, "Order not found");

            var updatedOrder = order with { Status = "cancelled", UpdatedAt = DateTime.UtcNow };
            _orders[request.OrderId] = updatedOrder;

            await _auditTrail.LogAsync("FX.CancelOrder", new { request.OrderId, request.Reason });
            _logger.LogInformation("Cancelled FX order {OrderId}", request.OrderId);

            return new CancelFXOrderResult(true, request.OrderId, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to cancel FX order {OrderId}", request.OrderId);
            return new CancelFXOrderResult(false, request.OrderId, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<QueryFXOrdersResult> QueryFXOrdersAsync(QueryFXOrdersRequest request, CancellationToken ct = default)
    {
        var query = _orders.Values.AsEnumerable();

        if (!string.IsNullOrEmpty(request.AccountId))
            query = query.Where(o => o.OrderId.Contains(request.AccountId));
        if (!string.IsNullOrEmpty(request.Status))
            query = query.Where(o => o.Status == request.Status);
        if (!string.IsNullOrEmpty(request.BaseCurrency))
            query = query.Where(o => o.BaseCurrency == request.BaseCurrency);
        if (request.StartDate.HasValue)
            query = query.Where(o => o.CreatedAt >= request.StartDate.Value);
        if (request.EndDate.HasValue)
            query = query.Where(o => o.CreatedAt <= request.EndDate.Value);

        var totalCount = query.Count();
        var orders = query.OrderByDescending(o => o.CreatedAt).Take(request.PageSize)
            .Select(o => new FXOrderSummaryDto(o.OrderId, o.OrderType, $"{o.BaseCurrency}/{o.QuoteCurrency}", o.Side, o.Amount, o.FilledAmount, o.Status, o.CreatedAt)).ToList();

        return Task.FromResult(new QueryFXOrdersResult(true, orders, null, totalCount, null));
    }

    public async Task<CreateHedgeResult> CreateHedgeAsync(CreateHedgeRequest request, CancellationToken ct = default)
    {
        try
        {
            var hedgeId = $"HDG-{Guid.NewGuid():N}";
            var contractId = $"CTR-{Guid.NewGuid():N}";
            var premium = request.NotionalAmount * 0.005m;
            var createdAt = DateTime.UtcNow;

            var hedge = new HedgeRecord(hedgeId, contractId, request.HedgeType, request.BaseCurrency, request.QuoteCurrency,
                request.NotionalAmount, request.StrikeRate, request.MaturityDate, "active", premium, createdAt);
            _hedges[hedgeId] = hedge;

            await _auditTrail.LogAsync("FX.CreateHedge", new { hedgeId, contractId, request.HedgeType, request.NotionalAmount, request.StrikeRate });
            _logger.LogInformation("Created hedge {HedgeId} for {Amount} {Base}/{Quote} at strike {Strike}",
                hedgeId, request.NotionalAmount, request.BaseCurrency, request.QuoteCurrency, request.StrikeRate);

            return new CreateHedgeResult(true, hedgeId, contractId, premium, createdAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create hedge");
            return new CreateHedgeResult(false, string.Empty, string.Empty, 0, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetHedgePositionResult> GetHedgePositionAsync(string hedgeId, CancellationToken ct = default)
    {
        if (_hedges.TryGetValue(hedgeId, out var hedge))
        {
            var currentRate = CalculateMidRate(hedge.BaseCurrency, hedge.QuoteCurrency);
            var markToMarket = (currentRate - hedge.StrikeRate) * hedge.NotionalAmount;

            return Task.FromResult(new GetHedgePositionResult(true, hedge.HedgeId, hedge.HedgeType, hedge.BaseCurrency,
                hedge.QuoteCurrency, hedge.NotionalAmount, hedge.StrikeRate, currentRate, markToMarket, hedge.MaturityDate, hedge.Status, null));
        }
        return Task.FromResult(new GetHedgePositionResult(false, hedgeId, string.Empty, string.Empty, string.Empty, 0, 0, 0, 0, DateTime.MinValue, "not_found", "Hedge not found"));
    }

    public async Task<CloseHedgeResult> CloseHedgeAsync(CloseHedgeRequest request, CancellationToken ct = default)
    {
        try
        {
            if (!_hedges.TryGetValue(request.HedgeId, out var hedge))
                return new CloseHedgeResult(false, request.HedgeId, 0, DateTime.UtcNow, "Hedge not found");

            var currentRate = CalculateMidRate(hedge.BaseCurrency, hedge.QuoteCurrency);
            var settlementAmount = (currentRate - hedge.StrikeRate) * hedge.NotionalAmount;

            var updatedHedge = hedge with { Status = "closed" };
            _hedges[request.HedgeId] = updatedHedge;

            await _auditTrail.LogAsync("FX.CloseHedge", new { request.HedgeId, settlementAmount, request.CloseReason });
            _logger.LogInformation("Closed hedge {HedgeId} with settlement {Settlement}", request.HedgeId, settlementAmount);

            return new CloseHedgeResult(true, request.HedgeId, settlementAmount, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to close hedge {HedgeId}", request.HedgeId);
            return new CloseHedgeResult(false, request.HedgeId, 0, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetMarketDataResult> GetMarketDataAsync(GetMarketDataRequest request, CancellationToken ct = default)
    {
        var parts = request.CurrencyPair.Split('/');
        if (parts.Length != 2)
            return Task.FromResult(new GetMarketDataResult(false, request.CurrencyPair, 0, 0, 0, 0, 0, 0, DateTime.UtcNow, "Invalid currency pair format"));

        var midRate = CalculateMidRate(parts[0], parts[1]);
        var spread = midRate * 0.001m;

        return Task.FromResult(new GetMarketDataResult(true, request.CurrencyPair, midRate - spread, midRate + spread,
            midRate * 1.02m, midRate * 0.98m, 1000000000m, 0.5m, DateTime.UtcNow, null));
    }

    private decimal CalculateMidRate(string baseCurrency, string quoteCurrency)
    {
        var baseRate = _baseRates.GetValueOrDefault(baseCurrency.ToUpper(), 1.0m);
        var quoteRate = _baseRates.GetValueOrDefault(quoteCurrency.ToUpper(), 1.0m);
        return quoteRate / baseRate;
    }

    private record FXOrderRecord(string OrderId, string OrderType, string BaseCurrency, string QuoteCurrency, string Side, decimal Amount, decimal FilledAmount, decimal? LimitRate, decimal? AverageRate, string Status, DateTime CreatedAt, DateTime? UpdatedAt);
    private record ConversionQuoteRecord(string QuoteId, string FromCurrency, string ToCurrency, decimal FromAmount, decimal ToAmount, decimal Rate, decimal Fee, DateTime ValidUntil);
    private record HedgeRecord(string HedgeId, string ContractId, string HedgeType, string BaseCurrency, string QuoteCurrency, decimal NotionalAmount, decimal StrikeRate, DateTime MaturityDate, string Status, decimal Premium, DateTime CreatedAt);
}
