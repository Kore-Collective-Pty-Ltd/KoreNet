using System.Data.Common;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Finality;
using KoreOracle.Module.Services;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;

namespace KoreOracle.Module;

public static class KoreOracleApiEndpoints
{
    public static RouteGroupBuilder MapKoreOracleApi(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/v1");

        group.MapGet("/price-feed/{assetPair}/samples", GetPriceSamplesAsync);
        group.MapGet("/price-feed/{assetPair}/historical", GetHistoricalPriceAsync);
        group.MapGet("/price-feed/batch", GetPriceBatchAsync);
        group.MapGet("/fx/rate", GetExchangeRateAsync);
        group.MapGet("/fx/cross", GetCrossRatesAsync);
        group.MapGet("/market/summary", GetMarketSummaryAsync);
        group.MapGet("/market/{symbol}", GetMarketDataAsync);
        group.MapGet("/chain/{network}/{dataType}", GetBlockchainDataAsync);
        group.MapGet("/integrity/verify", VerifyIntegrityAsync);
        group.MapGet("/provenance/{dataId}", GetProvenanceAsync);
        group.MapGet("/payment-finality/{paymentId}", GetPaymentFinalityAsync);
        group.RequireAuthorization("KoreOracle.Read");

        return group;
    }

    private static async Task<IResult> GetPriceSamplesAsync(
        string assetPair,
        IOracleProviderClient provider,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () => Results.Ok(new
        {
            assetPair,
            samples = (await provider.GetPriceSamplesAsync(assetPair, cancellationToken))
                .Select(sample => new { price = sample.Price, timestamp = sample.Timestamp, source = sample.Source })
        }));

    private static async Task<IResult> GetHistoricalPriceAsync(
        string assetPair,
        DateTime ts,
        IOracleProviderClient provider,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () =>
        {
            var sample = await provider.GetHistoricalPriceAsync(assetPair, ts, cancellationToken);
            return Results.Ok(new { assetPair, price = sample.Price, timestamp = sample.Timestamp, source = "Kraken" });
        });

    private static async Task<IResult> GetPriceBatchAsync(
        string[] pair,
        IOracleProviderClient provider,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () =>
        {
            if (pair.Length is < 1 or > 50)
            {
                return Results.BadRequest(Error(context, "Between 1 and 50 asset pairs are required"));
            }

            var feeds = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase);
            foreach (var assetPair in pair.Distinct(StringComparer.OrdinalIgnoreCase))
            {
                var sourceFeeds = await provider.GetPriceSourceFeedsAsync(assetPair, cancellationToken);
                feeds[assetPair] = new
                {
                    sources = sourceFeeds.Select(feed => new
                    {
                        source = feed.Source,
                        samples = feed.Samples.Select(sample => new { price = sample.Price, timestamp = sample.Timestamp })
                    })
                };
            }
            return Results.Ok(new { feeds });
        });

    private static async Task<IResult> GetExchangeRateAsync(
        string from,
        string to,
        IOracleProviderClient provider,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () =>
        {
            var rate = await provider.GetExchangeRateAsync(from, to, cancellationToken);
            return Results.Ok(new
            {
                fromCurrency = from.ToUpperInvariant(),
                toCurrency = to.ToUpperInvariant(),
                rate,
                inverseRate = 1m / rate,
                source = "Coinbase",
                timestamp = DateTime.UtcNow
            });
        });

    private static async Task<IResult> GetCrossRatesAsync(
        string @base,
        string[] to,
        IOracleProviderClient provider,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () =>
        {
            if (to.Length is < 1 or > 20)
            {
                return Results.BadRequest(Error(context, "Between 1 and 20 target currencies are required"));
            }

            var rates = new Dictionary<string, decimal>(StringComparer.OrdinalIgnoreCase);
            foreach (var target in to.Distinct(StringComparer.OrdinalIgnoreCase))
            {
                rates[target.ToUpperInvariant()] = await provider.GetExchangeRateAsync(@base, target, cancellationToken);
            }
            return Results.Ok(new { baseCurrency = @base.ToUpperInvariant(), rates, source = "Coinbase", timestamp = DateTime.UtcNow });
        });

    private static async Task<IResult> GetMarketDataAsync(
        string symbol,
        IOracleProviderClient provider,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () => Results.Ok(
            await provider.GetMarketDataAsync(symbol, cancellationToken)));

    private static async Task<IResult> GetMarketSummaryAsync(
        string[] symbol,
        IOracleProviderClient provider,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () =>
        {
            if (symbol.Length is < 1 or > 100)
            {
                return Results.BadRequest(Error(context, "Between 1 and 100 symbols are required"));
            }

            var markets = new List<OracleMarketSnapshot>();
            foreach (var item in symbol.Distinct(StringComparer.OrdinalIgnoreCase))
            {
                markets.Add(await provider.GetMarketDataAsync(item, cancellationToken));
            }
            return Results.Ok(new { markets, source = "Kraken", timestamp = DateTime.UtcNow });
        });

    private static async Task<IResult> ExecuteAsync(HttpContext context, Func<Task<IResult>> operation)
    {
        try
        {
            return await operation();
        }
        catch (ArgumentException exception)
        {
            return Results.BadRequest(Error(context, exception.Message));
        }
        catch (Exception exception) when (exception is OracleProviderException or HttpRequestException or TaskCanceledException or DbException)
        {
            var correlationId = GetCorrelationId(context);
            context.RequestServices.GetRequiredService<ILoggerFactory>()
                .CreateLogger("KoreOracle.Provider")
                .LogError(exception, "KoreOracle provider failure; correlationId={CorrelationId}", correlationId);
            await PublishInfrastructureErrorAsync(context, "KOREORACLE_PROVIDER_UNAVAILABLE", exception.Message);
            return Results.Json(Error(context, "Oracle provider unavailable"), statusCode: StatusCodes.Status503ServiceUnavailable);
        }
    }

    private static async Task<IResult> GetBlockchainDataAsync(
        string network,
        string dataType,
        IBlockchainReadClient chain,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () =>
        {
            var observation = await chain.GetDataAsync(network, dataType, cancellationToken);
            return Results.Ok(new
            {
                network = observation.Network,
                dataType = observation.DataType,
                value = observation.Value,
                unit = observation.Unit,
                blockNumber = observation.BlockNumber,
                source = observation.Source,
                timestamp = observation.Timestamp,
                additionalData = observation.AdditionalData
            });
        });

    private static async Task<IResult> GetProvenanceAsync(
        string dataId,
        IOracleProvenanceStore provenanceStore,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () =>
        {
            var provenance = await provenanceStore.GetAsync(dataId, cancellationToken);
            return Results.Ok(new
            {
                dataId = provenance.DataId,
                actualHash = provenance.ActualHash,
                epochId = provenance.EpochId,
                state = provenance.State,
                anchoredAtUtc = provenance.AnchoredAtUtc,
                sources = provenance.Sources,
                provenanceData = provenance.ProvenanceData
            });
        });

    private static async Task<IResult> VerifyIntegrityAsync(
        string id,
        string hash,
        IOracleProvenanceStore provenanceStore,
        IConfiguration configuration,
        HttpContext context,
        CancellationToken cancellationToken) =>
        await ExecuteAsync(context, async () =>
        {
            var verification = await provenanceStore.VerifyAsync(id, hash, cancellationToken);

            // Signed over the caller's ORIGINAL `hash`, not the normalised one the
            // store echoes back - the MCP client recomputes over exactly what it sent
            // and fails closed on any divergence.
            var signature = ComputeIntegritySignature(configuration, id, hash);

            return Results.Ok(new
            {
                dataId = verification.DataId,
                valid = verification.IsValid,
                actualHash = verification.ActualHash,
                expectedHash = verification.ExpectedHash,
                sources = verification.Sources,
                verifiedAt = verification.VerifiedAt,
                provenanceData = verification.ProvenanceData,
                signature,
                correlationId = GetCorrelationId(context),
                eventType = "koreoracle.integrity.verified"
            });
        });

    /// <remarks>
    /// Not <see cref="Common.Fabric.Security.LickSigner"/>: that signs
    /// <c>canonical + "\n" + ts</c> for request authentication. This envelope is signed
    /// over <c>dataId|expectedHash</c> with no timestamp, which is what the MCP client
    /// recomputes. Key derivation is kept identical to LickSigner so both agree.
    /// </remarks>
    internal static string ComputeIntegritySignature(
        IConfiguration configuration,
        string dataId,
        string expectedHash)
    {
        var secret = configuration["LICK:HmacKey"]
            ?? configuration["KORE_LICK_HMAC_KEY"]
            ?? configuration["Lick:HmacKey"];
        if (string.IsNullOrWhiteSpace(secret))
        {
            throw new OracleProviderException(
                "LICK HMAC key is not configured; refusing to return an unsigned integrity verification");
        }

        byte[] key;
        try
        {
            key = Convert.FromBase64String(secret);
        }
        catch (FormatException)
        {
            key = Encoding.UTF8.GetBytes(secret);
        }

        using var hmac = new HMACSHA256(key);
        var signature = hmac.ComputeHash(Encoding.UTF8.GetBytes($"{dataId}|{expectedHash}"));
        return Convert.ToHexString(signature).ToLowerInvariant();
    }

    private static async Task PublishInfrastructureErrorAsync(
        HttpContext context,
        string code,
        string detail)
    {
        var correlationId = GetCorrelationId(context);
        var logger = context.RequestServices.GetRequiredService<ILoggerFactory>()
            .CreateLogger("KoreOracle.EventBus");
        try
        {
            var errorEvent = new KoreNetEvent
            {
                EventType = "koreoracle.error",
                Topic = "korenet-infrastructure-errors",
                CorrelationId = correlationId,
                Source = "KoreOracle.Module",
                Timestamp = DateTime.UtcNow,
                Payload = new
                {
                    code,
                    severity = "HIGH",
                    detail,
                    path = context.Request.Path.Value,
                    causationId = context.Request.Headers["x-causation-id"].FirstOrDefault(),
                    tenantId = context.Request.Headers["x-tenant-id"].FirstOrDefault()
                }
            };
            await context.RequestServices.GetRequiredService<IEventPublisher>()
                .PublishAsync("korenet-infrastructure-errors", errorEvent, context.RequestAborted);
        }
        catch (Exception publishException)
        {
            logger.LogCritical(
                publishException,
                "Failed to publish KoreOracle infrastructure error; correlationId={CorrelationId}; code={Code}",
                correlationId,
                code);
        }
    }

    private static object Error(HttpContext context, string message) => new
    {
        error = message,
        correlationId = GetCorrelationId(context),
        causationId = context.Request.Headers["x-causation-id"].FirstOrDefault(),
        tenantId = context.Request.Headers["x-tenant-id"].FirstOrDefault(),
        timestampUtc = DateTime.UtcNow,
        eventType = "koreoracle.request.rejected"
    };

    private static string GetCorrelationId(HttpContext context)
    {
        var supplied = context.Request.Headers["x-correlation-id"].FirstOrDefault();
        return string.IsNullOrWhiteSpace(supplied) ? context.TraceIdentifier : supplied;
    }

    /// <summary>
    /// Evidence assessment for a payment, read from PCF's Payment Finality Vector.
    /// KoreOracle does not compute finality; it reports PCF's verdict and says
    /// INSUFFICIENT_VERIFICATION whenever the vector is not FINAL or unavailable.
    /// </summary>
    private static async Task<IResult> GetPaymentFinalityAsync(
        string paymentId,
        IPaymentFinalityVectorClient finality,
        CancellationToken cancellationToken)
    {
        var lookup = await finality.GetAsync(paymentId, cancellationToken);
        if (lookup.Vector is null)
            return Results.Json(new { paymentId, assessment = "INSUFFICIENT_VERIFICATION", reason = lookup.Unavailable }, statusCode: StatusCodes.Status503ServiceUnavailable);
        var v = lookup.Vector;
        var assessment = PaymentFinalityPolicy.IsFinal(v)
            ? "VERIFIED_FINAL"
            : v.FinalityState is "DISPUTED" or "REFUTED" ? v.FinalityState : "INSUFFICIENT_VERIFICATION";
        return Results.Ok(new { paymentId, assessment, source = "payment-confirmation-fabric", vector = v });
    }
}
