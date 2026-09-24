using System.Net;
using System.Text;
using KoreNet.Companion.Core;
using Xunit;

namespace KoreNet.Companion.Core.Tests;

/// <summary>Canned-response handler so the client is testable without a server.</summary>
internal sealed class StubHandler : HttpMessageHandler
{
    private readonly Func<HttpRequestMessage, HttpResponseMessage> _responder;

    public StubHandler(Func<HttpRequestMessage, HttpResponseMessage> responder) =>
        _responder = responder;

    protected override Task<HttpResponseMessage> SendAsync(
        HttpRequestMessage request, CancellationToken cancellationToken) =>
        Task.FromResult(_responder(request));
}

public class CompanionTests
{
    private const string OverviewJson = """
    {
      "posture": "AMBER",
      "fleet": {"total": 3, "counts": {"healthy": 2, "degraded": 1, "down": 0, "stale": 0}, "healthyRatio": 0.667},
      "threats": {"active": 1, "bySeverity": {"HIGH": 1}},
      "compliance": {"total": 2, "byStatus": {"PASS": 2}},
      "risk": {"total": 0, "byLevel": {}}
    }
    """;

    private static HttpClient ClientReturning(HttpStatusCode code, string body) =>
        new(new StubHandler(_ => new HttpResponseMessage(code)
        {
            Content = new StringContent(body, Encoding.UTF8, "application/json"),
        }))
        { BaseAddress = new Uri("http://localhost:8080") };

    private static HttpClient ClientThrowing() =>
        new(new StubHandler(_ => throw new HttpRequestException("network down")))
        { BaseAddress = new Uri("http://localhost:8080") };

    [Theory]
    [InlineData("GREEN", Posture.Green)]
    [InlineData("AMBER", Posture.Amber)]
    [InlineData("RED", Posture.Red)]
    [InlineData("weird", Posture.Unknown)]
    public void PostureMap_parses(string input, Posture expected) =>
        Assert.Equal(expected, PostureMap.Parse(input));

    [Fact]
    public void PostureMap_colors_are_distinct()
    {
        Assert.Equal("#1A7F37", PostureMap.Color(Posture.Green));
        Assert.Equal("#CF222E", PostureMap.Color(Posture.Red));
        Assert.NotEqual(PostureMap.Color(Posture.Green), PostureMap.Color(Posture.Amber));
    }

    [Fact]
    public async Task Client_parses_overview()
    {
        var client = new AgentOsClient(ClientReturning(HttpStatusCode.OK, OverviewJson));
        var ov = await client.GetOverviewAsync();
        Assert.NotNull(ov);
        Assert.Equal("AMBER", ov!.Posture);
        Assert.Equal(3, ov.Fleet.Total);
        Assert.Equal(1, ov.Threats.BySeverity["HIGH"]);
    }

    [Fact]
    public async Task Service_returns_live_and_caches()
    {
        var svc = new CompanionService(
            new AgentOsClient(ClientReturning(HttpStatusCode.OK, OverviewJson)));
        var snap = await svc.RefreshAsync();
        Assert.False(snap.FromCache);
        Assert.Equal(Posture.Amber, snap.Posture);
        Assert.Null(snap.Error);
    }

    [Fact]
    public async Task Service_falls_back_to_cache_when_offline()
    {
        var cache = new OfflineCache<OverviewDto>();
        // Prime the cache from a successful call.
        var online = new CompanionService(
            new AgentOsClient(ClientReturning(HttpStatusCode.OK, OverviewJson)), cache);
        await online.RefreshAsync();

        // Now the network is down — the same cache yields a stale snapshot.
        var offline = new CompanionService(new AgentOsClient(ClientThrowing()), cache);
        var snap = await offline.RefreshAsync();
        Assert.True(snap.FromCache);
        Assert.Equal(Posture.Amber, snap.Posture);
        Assert.NotNull(snap.Error);
        Assert.NotNull(snap.CacheAge);
    }

    [Fact]
    public async Task Service_throws_when_offline_and_no_cache()
    {
        var svc = new CompanionService(new AgentOsClient(ClientThrowing()));
        await Assert.ThrowsAsync<HttpRequestException>(() => svc.RefreshAsync());
    }

    [Fact]
    public void OfflineCache_reports_age()
    {
        var t = DateTimeOffset.UtcNow;
        var cache = new OfflineCache<OverviewDto>(() => t);
        Assert.False(cache.HasValue);
        cache.Set(new OverviewDto("GREEN",
            new FleetHealthDto(0, new FleetCounts(0, 0, 0, 0), 1.0),
            new ThreatCentreDto(0, new()), new ComplianceCentreDto(0, new()),
            new RiskCentreDto(0, new())));
        t = t.AddSeconds(30);
        var (value, age) = cache.Get();
        Assert.NotNull(value);
        Assert.Equal(TimeSpan.FromSeconds(30), age);
    }
}
