using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreOracle.Module.Services;

public sealed record OraclePriceSample(decimal Price, DateTime Timestamp, string Source);

public sealed record OracleSourceFeed(string Source, IReadOnlyList<OraclePriceSample> Samples);

public sealed record OracleMarketSnapshot(
    string Symbol,
    decimal Last,
    decimal Bid,
    decimal Ask,
    decimal Volume24h,
    decimal High24h,
    decimal Low24h,
    decimal Open24h,
    string Source,
    DateTime Timestamp);

public sealed class OracleProviderException(string message, Exception? innerException = null)
    : Exception(message, innerException);

public interface IOracleProviderClient
{
    Task<IReadOnlyList<OraclePriceSample>> GetPriceSamplesAsync(string assetPair, CancellationToken cancellationToken);
    Task<IReadOnlyList<OracleSourceFeed>> GetPriceSourceFeedsAsync(string assetPair, CancellationToken cancellationToken);
    Task<OraclePriceSample> GetHistoricalPriceAsync(string assetPair, DateTime timestamp, CancellationToken cancellationToken);
    Task<OracleMarketSnapshot> GetMarketDataAsync(string symbol, CancellationToken cancellationToken);
    Task<decimal> GetExchangeRateAsync(string fromCurrency, string toCurrency, CancellationToken cancellationToken);
}

public sealed partial class OracleProviderClient : IOracleProviderClient
{
    private const string KrakenClientName = "KoreOracle.Kraken";
    private const string CoinbaseClientName = "KoreOracle.Coinbase";
    private readonly IHttpClientFactory _httpClientFactory;

    public OracleProviderClient(IHttpClientFactory httpClientFactory)
    {
        _httpClientFactory = httpClientFactory;
    }

    public async Task<IReadOnlyList<OraclePriceSample>> GetPriceSamplesAsync(
        string assetPair,
        CancellationToken cancellationToken)
    {
        var pair = NormalizeAssetPair(assetPair);
        using var response = await _httpClientFactory.CreateClient(KrakenClientName)
            .GetAsync($"OHLC?pair={Uri.EscapeDataString(pair)}&interval=1", cancellationToken);
        using var document = await ReadProviderResponseAsync(response, "Kraken OHLC", cancellationToken);
        var rows = GetKrakenResult(document.RootElement).EnumerateArray().ToArray();
        if (rows.Length < 3)
        {
            throw new OracleProviderException($"Kraken returned only {rows.Length} samples for {assetPair}");
        }

        return rows.TakeLast(10).Select(ParseOhlcSample).ToArray();
    }

    public async Task<IReadOnlyList<OracleSourceFeed>> GetPriceSourceFeedsAsync(
        string assetPair,
        CancellationToken cancellationToken)
    {
        var feeds = new List<OracleSourceFeed>
        {
            new("Kraken", await GetKrakenTradeSamplesAsync(assetPair, cancellationToken))
        };

        IReadOnlyList<OraclePriceSample> coinbaseSamples = Array.Empty<OraclePriceSample>();
        try
        {
            coinbaseSamples = await GetCoinbaseSpotSamplesAsync(assetPair, cancellationToken);
        }
        catch (Exception exception) when (exception is OracleProviderException or HttpRequestException or TaskCanceledException)
        {
            // Source preserved with no samples so the caller reports it as
            // discarded rather than silently dropping the provider.
        }
        feeds.Add(new OracleSourceFeed("Coinbase", coinbaseSamples));

        return feeds;
    }

    private async Task<IReadOnlyList<OraclePriceSample>> GetKrakenTradeSamplesAsync(
        string assetPair,
        CancellationToken cancellationToken)
    {
        var pair = NormalizeAssetPair(assetPair);
        using var response = await _httpClientFactory.CreateClient(KrakenClientName)
            .GetAsync($"Trades?pair={Uri.EscapeDataString(pair)}&count=10", cancellationToken);
        using var document = await ReadProviderResponseAsync(response, "Kraken trades", cancellationToken);
        var rows = GetKrakenResult(document.RootElement).EnumerateArray().ToArray();
        if (rows.Length < 3)
        {
            throw new OracleProviderException($"Kraken returned only {rows.Length} trades for {assetPair}");
        }

        return rows.TakeLast(10).Select(ParseTradeSample).ToArray();
    }

    private async Task<IReadOnlyList<OraclePriceSample>> GetCoinbaseSpotSamplesAsync(
        string assetPair,
        CancellationToken cancellationToken)
    {
        var normalized = Uri.UnescapeDataString(assetPair).Trim().ToUpperInvariant();
        if (!AssetPairPattern().IsMatch(normalized))
        {
            throw new ArgumentException("Asset pair must use BASE/QUOTE format", nameof(assetPair));
        }
        var pair = normalized.Replace('/', '-');
        var samples = new List<OraclePriceSample>(3);
        for (var index = 0; index < 3; index++)
        {
            using var response = await _httpClientFactory.CreateClient(CoinbaseClientName)
                .GetAsync($"prices/{Uri.EscapeDataString(pair)}/spot", cancellationToken);
            using var document = await ReadProviderResponseAsync(response, "Coinbase spot", cancellationToken);
            var amount = ParseDecimal(document.RootElement.GetProperty("data").GetProperty("amount"));
            if (amount <= 0)
            {
                throw new OracleProviderException("Coinbase returned a non-positive spot price");
            }
            samples.Add(new OraclePriceSample(amount, DateTime.UtcNow, "Coinbase"));
        }
        return samples;
    }

    public async Task<OraclePriceSample> GetHistoricalPriceAsync(
        string assetPair,
        DateTime timestamp,
        CancellationToken cancellationToken)
    {
        if (timestamp.Kind == DateTimeKind.Unspecified)
        {
            timestamp = DateTime.SpecifyKind(timestamp, DateTimeKind.Utc);
        }
        timestamp = timestamp.ToUniversalTime();
        var pair = NormalizeAssetPair(assetPair);
        var since = new DateTimeOffset(timestamp.AddMinutes(-1)).ToUnixTimeSeconds();
        using var response = await _httpClientFactory.CreateClient(KrakenClientName)
            .GetAsync($"OHLC?pair={Uri.EscapeDataString(pair)}&interval=1&since={since}", cancellationToken);
        using var document = await ReadProviderResponseAsync(response, "Kraken historical OHLC", cancellationToken);
        var samples = GetKrakenResult(document.RootElement).EnumerateArray().Select(ParseOhlcSample).ToArray();
        if (samples.Length == 0)
        {
            throw new OracleProviderException($"Kraken returned no historical samples for {assetPair}");
        }

        return samples.MinBy(sample => Math.Abs((sample.Timestamp - timestamp).Ticks))!;
    }

    public async Task<OracleMarketSnapshot> GetMarketDataAsync(
        string symbol,
        CancellationToken cancellationToken)
    {
        var pair = NormalizeAssetPair(symbol);
        using var response = await _httpClientFactory.CreateClient(KrakenClientName)
            .GetAsync($"Ticker?pair={Uri.EscapeDataString(pair)}", cancellationToken);
        using var document = await ReadProviderResponseAsync(response, "Kraken ticker", cancellationToken);
        var ticker = GetKrakenResult(document.RootElement);
        return new OracleMarketSnapshot(
            symbol.ToUpperInvariant(),
            ParseDecimal(ticker.GetProperty("c")[0]),
            ParseDecimal(ticker.GetProperty("b")[0]),
            ParseDecimal(ticker.GetProperty("a")[0]),
            ParseDecimal(ticker.GetProperty("v")[1]),
            ParseDecimal(ticker.GetProperty("h")[1]),
            ParseDecimal(ticker.GetProperty("l")[1]),
            ParseDecimal(ticker.GetProperty("o")),
            "Kraken",
            DateTime.UtcNow);
    }

    public async Task<decimal> GetExchangeRateAsync(
        string fromCurrency,
        string toCurrency,
        CancellationToken cancellationToken)
    {
        var from = NormalizeCurrency(fromCurrency);
        var to = NormalizeCurrency(toCurrency);
        if (from == to)
        {
            return 1m;
        }

        using var response = await _httpClientFactory.CreateClient(CoinbaseClientName)
            .GetAsync($"exchange-rates?currency={Uri.EscapeDataString(from)}", cancellationToken);
        using var document = await ReadProviderResponseAsync(response, "Coinbase exchange rates", cancellationToken);
        var data = document.RootElement.GetProperty("data");
        if (!data.GetProperty("rates").TryGetProperty(to, out var rateElement))
        {
            throw new OracleProviderException($"Coinbase returned no {from}/{to} rate");
        }

        var rate = ParseDecimal(rateElement);
        if (rate <= 0)
        {
            throw new OracleProviderException($"Coinbase returned a non-positive {from}/{to} rate");
        }
        return rate;
    }

    private static async Task<JsonDocument> ReadProviderResponseAsync(
        HttpResponseMessage response,
        string provider,
        CancellationToken cancellationToken)
    {
        if (!response.IsSuccessStatusCode)
        {
            throw new OracleProviderException($"{provider} returned HTTP {(int)response.StatusCode}");
        }

        try
        {
            return await JsonDocument.ParseAsync(
                await response.Content.ReadAsStreamAsync(cancellationToken),
                cancellationToken: cancellationToken);
        }
        catch (JsonException exception)
        {
            throw new OracleProviderException($"{provider} returned malformed JSON", exception);
        }
    }

    private static JsonElement GetKrakenResult(JsonElement root)
    {
        var errors = root.GetProperty("error");
        if (errors.GetArrayLength() > 0)
        {
            throw new OracleProviderException($"Kraken rejected the request: {errors[0].GetString()}");
        }

        foreach (var property in root.GetProperty("result").EnumerateObject())
        {
            if (!property.NameEquals("last"))
            {
                return property.Value;
            }
        }
        throw new OracleProviderException("Kraken response did not contain a result payload");
    }

    private static OraclePriceSample ParseOhlcSample(JsonElement row)
    {
        if (row.GetArrayLength() < 5 || !row[0].TryGetInt64(out var unixSeconds))
        {
            throw new OracleProviderException("Kraken returned a malformed OHLC sample");
        }
        return new OraclePriceSample(
            ParseDecimal(row[4]),
            DateTimeOffset.FromUnixTimeSeconds(unixSeconds).UtcDateTime,
            "Kraken");
    }

    private static OraclePriceSample ParseTradeSample(JsonElement row)
    {
        if (row.GetArrayLength() < 3)
        {
            throw new OracleProviderException("Kraken returned a malformed trade sample");
        }
        return new OraclePriceSample(
            ParseDecimal(row[0]),
            DateTimeOffset.FromUnixTimeMilliseconds((long)(row[2].GetDouble() * 1000)).UtcDateTime,
            "Kraken");
    }

    private static long ParseUnixSeconds(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Number && element.TryGetInt64(out var value))
        {
            return value;
        }
        if (element.ValueKind == JsonValueKind.String &&
            long.TryParse(element.GetString(), NumberStyles.Integer, CultureInfo.InvariantCulture, out value))
        {
            return value;
        }
        throw new OracleProviderException("Provider returned a non-numeric timestamp");
    }

    private static decimal ParseDecimal(JsonElement element)
    {
        var text = element.ValueKind == JsonValueKind.String ? element.GetString() : element.GetRawText();
        if (!decimal.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out var value))
        {
            throw new OracleProviderException("Provider returned a non-numeric value");
        }
        return value;
    }

    private static string NormalizeAssetPair(string assetPair)
    {
        var normalized = Uri.UnescapeDataString(assetPair).Trim().ToUpperInvariant();
        if (!AssetPairPattern().IsMatch(normalized))
        {
            throw new ArgumentException("Asset pair must use BASE/QUOTE format", nameof(assetPair));
        }
        var parts = normalized.Split('/');
        var baseAsset = parts[0] == "BTC" ? "XBT" : parts[0];
        return $"{baseAsset}{parts[1]}";
    }

    private static string NormalizeCurrency(string currency)
    {
        var normalized = currency.Trim().ToUpperInvariant();
        if (!CurrencyPattern().IsMatch(normalized))
        {
            throw new ArgumentException("Currency must be a three-letter ISO code", nameof(currency));
        }
        return normalized;
    }

    [GeneratedRegex("^[A-Z0-9]{2,10}/[A-Z0-9]{2,10}$", RegexOptions.CultureInvariant)]
    private static partial Regex AssetPairPattern();

    [GeneratedRegex("^[A-Z]{3}$", RegexOptions.CultureInvariant)]
    private static partial Regex CurrencyPattern();
}
