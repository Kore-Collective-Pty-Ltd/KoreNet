using System.Net;
using KoreOracle.Module.Services;
using Xunit;

namespace KoreOracle.Module.Tests;

public sealed class OracleProviderClientTests
{
    [Fact]
    public async Task PriceSamples_UseKrakenRecordsWithoutInventingValues()
    {
        const string payload = """
            {"error":[],"result":{"XXBTZUSD":[[1700000000,"1","2","0.5","41000","1.5","12",3],[1700000060,"2","3","1","42000","2","13",4],[1700000120,"3","4","2","43000","3","14",5]],"last":1700000120}}
            """;
        var client = CreateClient(payload);

        var samples = await client.GetPriceSamplesAsync("BTC/USD", CancellationToken.None);

        Assert.Equal([41000m, 42000m, 43000m], samples.Select(sample => sample.Price));
        Assert.Equal(DateTimeOffset.FromUnixTimeSeconds(1700000000).UtcDateTime, samples[0].Timestamp);
    }

    [Fact]
    public async Task ExchangeRate_UsesCoinbaseRecord()
    {
        var client = CreateClient("{\"data\":{\"rates\":{\"ZAR\":\"18.75\"}}}");

        var rate = await client.GetExchangeRateAsync("USD", "ZAR", CancellationToken.None);

        Assert.Equal(18.75m, rate);
    }

    [Fact]
    public async Task ProviderFailure_IsFailClosed()
    {
        var client = CreateClient("{}", HttpStatusCode.BadGateway);

        var error = await Assert.ThrowsAsync<OracleProviderException>(() =>
            client.GetPriceSamplesAsync("BTC/USD", CancellationToken.None));

        Assert.Contains("HTTP 502", error.Message);
    }

    [Fact]
    public async Task InvalidPair_IsRejectedBeforeProviderCall()
    {
        var client = CreateClient("{}");

        await Assert.ThrowsAsync<ArgumentException>(() =>
            client.GetPriceSamplesAsync("BTC_USD", CancellationToken.None));
    }

    private static OracleProviderClient CreateClient(string payload, HttpStatusCode status = HttpStatusCode.OK)
    {
        var httpClient = new HttpClient(new StaticHandler(payload, status)) { BaseAddress = new Uri("https://provider.test/") };
        return new OracleProviderClient(new StaticFactory(httpClient));
    }

    private sealed class StaticFactory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }

    private sealed class StaticHandler(string payload, HttpStatusCode status) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) =>
            Task.FromResult(new HttpResponseMessage(status) { Content = new StringContent(payload) });
    }
}