using KoreOracle.Module.Services;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;

namespace KoreOracle.Module;

public static class KoreOracleApiEndpoints
{
    public static IEndpointRouteBuilder MapKoreOracleApi(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/v1").RequireAuthorization("KoreOracle.Read");
        group.MapGet("/price-feed/batch", GetPriceBatchAsync);
        group.MapGet("/price-feed/{assetPair}/historical", GetHistoricalPriceAsync);
        group.MapGet("/fx/rate", GetExchangeRateAsync);
        group.MapGet("/fx/cross", GetCrossRatesAsync);
        group.MapGet("/market/summary", GetMarketSummaryAsync);
        group.MapGet("/market/{symbol}", GetMarketDataAsync);
        group.MapGet("/chain/{network}/{dataType}", GetBlockchainDataAsync);
        group.MapGet("/integrity/verify", VerifyIntegrityAsync);
        group.MapGet("/provenance/{dataId}", GetProvenanceAsync);
        return endpoints;
    }

    private static Task<IResult> GetPriceBatchAsync(string[] pair, IOracleProviderClient provider, HttpContext context, CancellationToken cancellationToken) => ExecuteAsync(context, async () =>
    {
        if (pair.Length is < 1 or > 50) return Results.BadRequest(Error(context, "Between 1 and 50 asset pairs are required"));
        var feeds = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase);
        foreach (var assetPair in pair.Distinct(StringComparer.OrdinalIgnoreCase)) feeds[assetPair] = new { samples = (await provider.GetPriceSamplesAsync(assetPair, cancellationToken)).Select(sample => new { price = sample.Price, timestamp = sample.Timestamp }) };
        return Results.Ok(new { feeds });
    });

    private static Task<IResult> GetHistoricalPriceAsync(string assetPair, DateTime ts, IOracleProviderClient provider, HttpContext context, CancellationToken cancellationToken) => ExecuteAsync(context, async () => { var sample = await provider.GetHistoricalPriceAsync(assetPair, ts, cancellationToken); return Results.Ok(new { assetPair, price = sample.Price, timestamp = sample.Timestamp, source = "Kraken" }); });
    private static Task<IResult> GetExchangeRateAsync(string from, string to, IOracleProviderClient provider, HttpContext context, CancellationToken cancellationToken) => ExecuteAsync(context, async () => { var rate = await provider.GetExchangeRateAsync(from, to, cancellationToken); return Results.Ok(new { fromCurrency = from.ToUpperInvariant(), toCurrency = to.ToUpperInvariant(), rate, inverseRate = 1m / rate, source = "Coinbase", timestamp = DateTime.UtcNow }); });
    private static Task<IResult> GetCrossRatesAsync(string @base, string[] to, IOracleProviderClient provider, HttpContext context, CancellationToken cancellationToken) => ExecuteAsync(context, async () => { if (to.Length is < 1 or > 20) return Results.BadRequest(Error(context, "Between 1 and 20 target currencies are required")); var rates = new Dictionary<string, decimal>(StringComparer.OrdinalIgnoreCase); foreach (var target in to.Distinct(StringComparer.OrdinalIgnoreCase)) rates[target.ToUpperInvariant()] = await provider.GetExchangeRateAsync(@base, target, cancellationToken); return Results.Ok(new { baseCurrency = @base.ToUpperInvariant(), rates, source = "Coinbase", timestamp = DateTime.UtcNow }); });
    private static Task<IResult> GetMarketDataAsync(string symbol, IOracleProviderClient provider, HttpContext context, CancellationToken cancellationToken) => ExecuteAsync(context, async () => Results.Ok(await provider.GetMarketDataAsync(symbol, cancellationToken)));
    private static Task<IResult> GetMarketSummaryAsync(string[] symbol, IOracleProviderClient provider, HttpContext context, CancellationToken cancellationToken) => ExecuteAsync(context, async () => { if (symbol.Length is < 1 or > 100) return Results.BadRequest(Error(context, "Between 1 and 100 symbols are required")); var markets = new List<OracleMarketSnapshot>(); foreach (var item in symbol.Distinct(StringComparer.OrdinalIgnoreCase)) markets.Add(await provider.GetMarketDataAsync(item, cancellationToken)); return Results.Ok(new { markets, source = "Kraken", timestamp = DateTime.UtcNow }); });
    private static Task<IResult> GetBlockchainDataAsync(string network, string dataType, IBlockchainReadClient provider, HttpContext context, CancellationToken cancellationToken) => ExecuteAsync(context, async () => Results.Ok(await provider.GetDataAsync(network, dataType, cancellationToken)));
    private static Task<IResult> VerifyIntegrityAsync(string id, string hash, IOracleProvenanceStore store, HttpContext context, CancellationToken cancellationToken) => ExecuteAsync(context, async () => Results.Ok(await store.VerifyAsync(id, hash, cancellationToken)));
    private static Task<IResult> GetProvenanceAsync(string dataId, IOracleProvenanceStore store, HttpContext context, CancellationToken cancellationToken) => ExecuteAsync(context, async () => Results.Ok(await store.GetAsync(dataId, cancellationToken)));

    private static async Task<IResult> ExecuteAsync(HttpContext context, Func<Task<IResult>> operation)
    {
        try { return await operation(); }
        catch (ArgumentException exception) { return Results.BadRequest(Error(context, exception.Message)); }
        catch (Exception exception) when (exception is OracleProviderException or HttpRequestException or TaskCanceledException)
        {
            var correlationId = GetCorrelationId(context);
            context.RequestServices.GetRequiredService<ILoggerFactory>().CreateLogger("KoreOracle.Provider").LogError(exception, "KoreOracle provider failure; correlationId={CorrelationId}", correlationId);
            await PublishInfrastructureErrorAsync(context, correlationId, exception.Message);
            return Results.Json(Error(context, "Oracle provider unavailable"), statusCode: StatusCodes.Status503ServiceUnavailable);
        }
    }

    private static async Task PublishInfrastructureErrorAsync(HttpContext context, string correlationId, string detail)
    {
        try
        {
            await context.RequestServices.GetRequiredService<IEventPublisher>().PublishAsync(
                "korenet-infrastructure-errors",
                new KoreNetEvent
                {
                    EventType = "koreoracle.error",
                    Topic = "korenet-infrastructure-errors",
                    CorrelationId = correlationId,
                    Source = "KoreOracle.Module",
                    Timestamp = DateTime.UtcNow,
                    Payload = new { code = "KOREORACLE_PROVIDER_UNAVAILABLE", severity = "HIGH", detail, path = context.Request.Path.Value }
                },
                context.RequestAborted);
        }
        catch (Exception publishException)
        {
            context.RequestServices.GetRequiredService<ILoggerFactory>().CreateLogger("KoreOracle.EventBus").LogCritical(publishException, "Failed to publish KoreOracle infrastructure error; correlationId={CorrelationId}", correlationId);
        }
    }

    private static object Error(HttpContext context, string message) => new { error = message, correlationId = GetCorrelationId(context), causationId = context.Request.Headers["x-causation-id"].FirstOrDefault(), tenantId = context.Request.Headers["x-tenant-id"].FirstOrDefault(), timestampUtc = DateTime.UtcNow, eventType = "koreoracle.request.rejected" };
    private static string GetCorrelationId(HttpContext context) => string.IsNullOrWhiteSpace(context.Request.Headers["x-correlation-id"].FirstOrDefault()) ? context.TraceIdentifier : context.Request.Headers["x-correlation-id"].First()!;
}