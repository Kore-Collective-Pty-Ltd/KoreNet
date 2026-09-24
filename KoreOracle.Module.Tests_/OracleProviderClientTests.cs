using System.Net;
using System.Text;
using KoreOracle.Module.Services;
using Xunit;

namespace KoreOracle.Module.Tests;

public sealed class OracleProviderClientTests
{
    [Fact]
    public async Task GetPriceSamplesAsync_ParsesKrakenOhlcWithoutInventingValues()
    {
        var client = CreateClient(krakenJson:
            """
            {"error":[],"result":{"XXBTZUSD":[
              [1710000000,"99","101","98","100","100","1",1],
              [1710000060,"100","102","99","101","101","2",2],
              [1710000120,"101","103","100","102","102","3",3]
            ],"last":1710000120}}
            """);

        var samples = await client.GetPriceSamplesAsync("BTC%2FUSD", CancellationToken.None);

        Assert.Equal(new[] { 100m, 101m, 102m }, samples.Select(sample => sample.Price));
        Assert.Equal(DateTimeOffset.FromUnixTimeSeconds(1710000120).UtcDateTime, samples[^1].Timestamp);
    }

    [Fact]
    public async Task GetMarketDataAsync_ParsesKrakenTickerFields()
    {
        var client = CreateClient(krakenJson:
            """
            {"error":[],"result":{"XXBTZUSD":{"a":["103","1","1"],"b":["102","1","1"],
            "c":["102.5","0.1"],"v":["10","20"],"h":["105","106"],"l":["95","94"],"o":"100"}}}
            """);

        var market = await client.GetMarketDataAsync("BTC/USD", CancellationToken.None);

        Assert.Equal(102.5m, market.Last);
        Assert.Equal(102m, market.Bid);
        Assert.Equal(103m, market.Ask);
        Assert.Equal(20m, market.Volume24h);
        Assert.Equal("Kraken", market.Source);
    }

    [Fact]
    public async Task GetExchangeRateAsync_ParsesPositiveCoinbaseRate()
    {
        var client = CreateClient(coinbaseJson:
            """{"data":{"currency":"USD","rates":{"ZAR":"18.75"}}}""");

        var rate = await client.GetExchangeRateAsync("usd", "zar", CancellationToken.None);

        Assert.Equal(18.75m, rate);
    }

    [Fact]
    public async Task ProviderHttpFailure_ThrowsInsteadOfReturningZero()
    {
        var client = CreateClient(krakenStatus: HttpStatusCode.ServiceUnavailable);

        var exception = await Assert.ThrowsAsync<OracleProviderException>(
            () => client.GetMarketDataAsync("BTC/USD", CancellationToken.None));

        Assert.Contains("HTTP 503", exception.Message);
    }

    [Fact]
    public async Task NonPositiveExchangeRate_ThrowsInsteadOfReturningZero()
    {
        var client = CreateClient(coinbaseJson:
            """{"data":{"currency":"USD","rates":{"ZAR":"0"}}}""");

        await Assert.ThrowsAsync<OracleProviderException>(
            () => client.GetExchangeRateAsync("USD", "ZAR", CancellationToken.None));
    }

    [Fact]
    public async Task InvalidAssetPair_IsRejectedBeforeCallingProvider()
    {
        var client = CreateClient();

        await Assert.ThrowsAsync<ArgumentException>(
            () => client.GetPriceSamplesAsync("BTCUSD", CancellationToken.None));
    }

    private static OracleProviderClient CreateClient(
        string? krakenJson = null,
        string? coinbaseJson = null,
        HttpStatusCode krakenStatus = HttpStatusCode.OK,
        HttpStatusCode coinbaseStatus = HttpStatusCode.OK)
    {
        return new OracleProviderClient(new FakeHttpClientFactory(
            new HttpClient(new StaticResponseHandler(krakenStatus, krakenJson ?? "{}"))
            {
                BaseAddress = new Uri("https://kraken.test/")
            },
            new HttpClient(new StaticResponseHandler(coinbaseStatus, coinbaseJson ?? "{}"))
            {
                BaseAddress = new Uri("https://coinbase.test/")
            }));
    }

    private sealed class FakeHttpClientFactory(HttpClient kraken, HttpClient coinbase) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => name switch
        {
            "KoreOracle.Kraken" => kraken,
            "KoreOracle.Coinbase" => coinbase,
            _ => throw new InvalidOperationException($"Unexpected client name: {name}")
        };
    }

    private sealed class StaticResponseHandler(HttpStatusCode statusCode, string body) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) =>
            Task.FromResult(new HttpResponseMessage(statusCode)
            {
                Content = new StringContent(body, Encoding.UTF8, "application/json")
            });
    }
}
