using System.Net;
using System.Text.Json;
using MessagingRail.Adapters.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace MessagingRail.Adapters.Module.Tests;

public sealed class GatewayLedgerTests
{
    private const string Uetr = "23841fca-d342-43d6-ad64-efbc0816bfce";
    private const string Record = "{\"uetr\":\"23841fca-d342-43d6-ad64-efbc0816bfce\",\"rail\":\"SARB_RTGS_SAMOS\",\"amount\":12.50,\"currency\":\"ZAR\",\"state\":\"VISIBLE\",\"createdAt\":\"2026-09-10T10:00:00Z\"}";
    private sealed class Handler(HttpStatusCode status, string body) : HttpMessageHandler
    {
        public string? Url { get; private set; }
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            Url = request.RequestUri!.AbsoluteUri;
            return Task.FromResult(new HttpResponseMessage(status) { Content = new StringContent(body) });
        }
    }
    private sealed class Factory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }
    private static MessagingRailObApiGatewayService Service(HttpClient client) => new(new Factory(client),
        new ConfigurationBuilder().Build(), NullLogger<MessagingRailObApiGatewayService>.Instance);

    [Fact]
    public async Task ListPreservesSourceValuesWithoutInventingDirectionOrValueDate()
    {
        using var handler = new Handler(HttpStatusCode.OK, $"[{Record}]");
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages");
        Assert.Equal(HttpStatusCode.OK, result.StatusCode);
        using var json = JsonDocument.Parse(result.Body);
        var row = json.RootElement[0];
        Assert.Equal(Uetr, row.GetProperty("messageId").GetString());
        Assert.Equal(12.50m, row.GetProperty("amount").GetDecimal());
        Assert.Equal("UNKNOWN", row.GetProperty("direction").GetString());
        Assert.Equal(JsonValueKind.Null, row.GetProperty("valueDate").ValueKind);
        Assert.Equal("2026-09-10T10:00:00Z", row.GetProperty("receivedAt").GetString());
    }

    [Theory]
    [InlineData("{}")]
    [InlineData("[{\"currency\":\"ZAR\"}]")]
    [InlineData("<html>error</html>")]
    public async Task InvalidLedgerResponseIsNotAnEmptySuccess(string body)
    {
        using var handler = new Handler(HttpStatusCode.OK, body);
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages");
        Assert.Equal(HttpStatusCode.BadGateway, result.StatusCode);
    }

    [Fact]
    public async Task UpstreamFailureIsNotReportedAsNoRecords()
    {
        using var handler = new Handler(HttpStatusCode.ServiceUnavailable, "unavailable");
        using var client = new HttpClient(handler);
        Assert.Equal(HttpStatusCode.BadGateway, (await Service(client).ProxyGetAsync("PASA", "api/v1/messages")).StatusCode);
    }

    [Fact]
    public async Task EmptyLedgerReallyReturnsEmptyList()
    {
        using var handler = new Handler(HttpStatusCode.OK, "[]");
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("PASA", "api/v1/messages");
        Assert.Equal(HttpStatusCode.OK, result.StatusCode);
        Assert.Equal("[]", result.Body);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task DetailAndCorrelationUseExactLookup(bool correlate)
    {
        using var handler = new Handler(HttpStatusCode.OK, Record);
        using var client = new HttpClient(handler);
        var route = correlate ? "api/v1/correlation/uetr/" : "api/v1/messages/";
        var result = await Service(client).ProxyGetAsync("RTGS", route + Uetr);
        Assert.Equal(HttpStatusCode.OK, result.StatusCode);
        Assert.EndsWith("/api/sarb/rtgs/" + Uetr, handler.Url);
        using var json = JsonDocument.Parse(result.Body);
        if (correlate) Assert.True(json.RootElement.GetProperty("found").GetBoolean());
        else Assert.Equal(Uetr, json.RootElement.GetProperty("messageId").GetString());
    }

    [Fact]
    public async Task MissingLookupAndWrongRailNeverReturnARecord()
    {
        using var handler = new Handler(HttpStatusCode.NotFound, "{}");
        using var client = new HttpClient(handler);
        Assert.Equal(HttpStatusCode.NotFound, (await Service(client).ProxyGetAsync("RTGS", "api/v1/messages/" + Uetr)).StatusCode);
        var missing = await Service(client).ProxyGetAsync("RTGS", "api/v1/correlation/uetr/" + Uetr);
        using var json = JsonDocument.Parse(missing.Body);
        Assert.False(json.RootElement.GetProperty("found").GetBoolean());
        using var wrongHandler = new Handler(HttpStatusCode.OK, Record);
        using var wrongClient = new HttpClient(wrongHandler);
        Assert.Equal(HttpStatusCode.NotFound, (await Service(wrongClient).ProxyGetAsync("PASA", "api/v1/messages/" + Uetr)).StatusCode);
    }

    [Fact]
    public async Task MismatchedLookupCannotClaimCorrelation()
    {
        using var handler = new Handler(HttpStatusCode.OK, Record.Replace(Uetr, "23841fca-d342-43d6-ad64-efbc0816bfc0"));
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/correlation/uetr/" + Uetr);
        Assert.Equal(HttpStatusCode.BadGateway, result.StatusCode);
    }

    [Fact]
    public async Task MissingTimestampCannotBeReplacedWithCurrentTime()
    {
        using var handler = new Handler(HttpStatusCode.OK, "[" + Record.Replace(",\"createdAt\":\"2026-09-10T10:00:00Z\"", "") + "]");
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages");
        Assert.Equal(HttpStatusCode.BadGateway, result.StatusCode);
    }

    [Fact]
    public async Task QueryUetrUsesExactLookupAndReturnsAnArray()
    {
        using var handler = new Handler(HttpStatusCode.OK, Record);
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages?uetr=" + Uetr + "&maxResults=1");
        Assert.Equal(HttpStatusCode.OK, result.StatusCode);
        Assert.EndsWith("/api/sarb/rtgs/" + Uetr, handler.Url);
        using var document = JsonDocument.Parse(result.Body);
        Assert.Equal(JsonValueKind.Array, document.RootElement.ValueKind);
        Assert.Single(document.RootElement.EnumerateArray());
    }

    [Theory]
    [InlineData("fromDate=2026-09-10&toDate=2026-09-10", 1)]
    [InlineData("fromDate=2026-09-11", 0)]
    [InlineData("toDate=2026-09-09", 0)]
    [InlineData("fromDate=2026-09-10T12:00:00%2B02:00&toDate=2026-09-10T12:00:00%2B02:00", 1)]
    [InlineData("reference=BANK-REF", 1)]
    [InlineData("reference=OTHER", 0)]
    [InlineData("messageType=settlement", 1)]
    [InlineData("messageType=PAYMENT", 0)]
    public async Task QueryFiltersRespectRecordedValues(string query, int count)
    {
        var record = Record.Replace("\"state\":", "\"railReference\":\"BANK-REF\",\"state\":");
        using var handler = new Handler(HttpStatusCode.OK, "[" + record + "]");
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages?" + query);
        Assert.Equal(HttpStatusCode.OK, result.StatusCode);
        using var document = JsonDocument.Parse(result.Body);
        Assert.Equal(count, document.RootElement.GetArrayLength());
    }

    [Theory]
    [InlineData("maxResults=0")]
    [InlineData("maxResults=")]
    [InlineData("uetr=")]
    [InlineData("reference=%20")]
    [InlineData("fromDate=")]
    [InlineData("maxResults=-1")]
    [InlineData("maxResults=1001")]
    [InlineData("maxResults=5&maxResults=6")]
    [InlineData("uetr=invalid")]
    [InlineData("fromDate=not-a-date")]
    [InlineData("fromDate=2026-09-11&toDate=2026-09-09")]
    [InlineData("fromDate=2026-09-10T10:00:00")]
    [InlineData("unknownFilter=value")]
    public async Task InvalidQueryIsRejectedBeforeCallingConnector(string query)
    {
        using var handler = new Handler(HttpStatusCode.OK, "[]");
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages?" + query);
        Assert.Equal(HttpStatusCode.BadRequest, result.StatusCode);
        Assert.Null(handler.Url);
    }

    [Fact]
    public async Task QueryLimitIsApplied()
    {
        using var handler = new Handler(HttpStatusCode.OK, "[" + Record + "," + Record.Replace(Uetr, "23841fca-d342-43d6-ad64-efbc0816bfc0") + "]");
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages?maxResults=1");
        using var document = JsonDocument.Parse(result.Body);
        Assert.Equal(1, document.RootElement.GetArrayLength());
    }

    [Fact]
    public async Task DateFilterRejectsTimestampWithoutTimezone()
    {
        using var handler = new Handler(HttpStatusCode.OK, "[" + Record.Replace("10:00:00Z", "10:00:00") + "]");
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages?fromDate=2026-09-10");
        Assert.Equal(HttpStatusCode.BadGateway, result.StatusCode);
        Assert.Contains("ledger_query_failed", result.Body);
    }

    [Fact]
    public async Task MissingExactUetrReturnsEmptyQueryArray()
    {
        using var handler = new Handler(HttpStatusCode.NotFound, "{}");
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages?uetr=" + Uetr);
        Assert.Equal(HttpStatusCode.OK, result.StatusCode);
        Assert.Equal("[]", result.Body);
    }

    [Theory]
    [InlineData("reference=outside-window")]
    [InlineData("maxResults=1000")]
    public async Task CappedLedgerCannotProveFilteredAbsenceOrLargerCoverage(string query)
    {
        using var handler = new Handler(HttpStatusCode.OK, "[" + string.Join(',', Enumerable.Repeat(Record, 500)) + "]");
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "api/v1/messages?" + query);
        Assert.Equal(HttpStatusCode.BadGateway, result.StatusCode);
        Assert.Contains("ledger_query_coverage_incomplete", result.Body);
    }
}