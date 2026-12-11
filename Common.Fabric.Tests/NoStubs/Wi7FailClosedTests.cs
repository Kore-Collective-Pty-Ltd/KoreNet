using System.Net;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Health;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.NoStubs;

public class Wi7FailClosedTests
{
    private sealed class Handler(Func<HttpRequestMessage, HttpResponseMessage> respond) : HttpMessageHandler
    {
        public List<HttpRequestMessage> Requests { get; } = new();
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Requests.Add(request);
            return Task.FromResult(respond(request));
        }
    }

    [Theory]
    [InlineData("https://fabric.korenet.cloud/api/v1", "https://fabric.korenet.cloud/health/ready")]
    [InlineData("https://fabric.korenet.cloud/api/v1/", "https://fabric.korenet.cloud/health/ready")]
    [InlineData("http://fabric-data:8080", "http://fabric-data:8080/health/ready")]
    public void ReadinessUrl_TargetsFabricDataReadiness(string endpoint, string expected) =>
        Assert.Equal(expected, FabricDataReadinessProbe.ReadinessUrl(endpoint));

    [Theory]
    [InlineData(HttpStatusCode.OK, true)]
    [InlineData(HttpStatusCode.ServiceUnavailable, false)]
    public async Task Probe_ReflectsUpstreamReadiness(HttpStatusCode code, bool expected)
    {
        var h = new Handler(_ => new HttpResponseMessage(code));
        Assert.Equal(expected, await FabricDataReadinessProbe.ProbeAsync(new HttpClient(h), "https://f/api/v1", NullLogger.Instance));
        Assert.Equal(HttpMethod.Get, Assert.Single(h.Requests).Method);
    }

    [Fact]
    public async Task Probe_FailsClosedOnTransportErrorOrMissingEndpoint()
    {
        var h = new Handler(_ => throw new HttpRequestException("down"));
        Assert.False(await FabricDataReadinessProbe.ProbeAsync(new HttpClient(h), "https://f/api/v1", NullLogger.Instance));
        Assert.False(await FabricDataReadinessProbe.ProbeAsync(new HttpClient(h), "", NullLogger.Instance));
    }

    private static KORSOrchestrator Kors(string body)
    {
        var http = new HttpClient(new Handler(_ => new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body, Encoding.UTF8, "application/json"),
        })) { BaseAddress = new Uri("https://fabric.local") };
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(f => f.CreateClient(It.IsAny<string>())).Returns(http);
        var signer = new Mock<ILickSigner>();
        signer.Setup(s => s.Sign(It.IsAny<string>(), It.IsAny<long>())).Returns("sig");
        return new KORSOrchestrator(factory.Object, Mock.Of<IAuditTrail>(), signer.Object, NullLogger<KORSOrchestrator>.Instance);
    }

    [Fact]
    public async Task Kors_UpstreamAckWithoutMetrics_FailsClosed()
    {
        var kors = Kors("{}");
        var route = await kors.RouteTransactionsAsync("node-1");
        Assert.False(route.Success);
        Assert.Equal(0, route.TransactionsRouted);
        Assert.False((await kors.OptimiseRoutingAsync("node-1")).Success);
        Assert.False((await kors.ManageGatewaysAsync("node-1")).Success);
        Assert.False((await kors.MonitorThroughputAsync("node-1")).Success);
        var integrity = await kors.ValidateRoutingIntegrityAsync("node-1");
        Assert.False(integrity.Success);
        Assert.False(integrity.RoutingTableConsistent);
    }

    [Fact]
    public async Task Kors_ReportsUpstreamMetricsVerbatim()
    {
        var kors = Kors("""{ "transactionsRouted": 120, "transactionsFailed": 30, "averageLatencyMs": 4.5 }""");
        var r = await kors.RouteTransactionsAsync("node-1");
        Assert.True(r.Success);
        Assert.Equal(120, r.TransactionsRouted);
        Assert.Equal(30, r.TransactionsFailed);
        Assert.Equal(80.0, r.SuccessRate, 3);
        Assert.Equal(4.5, r.AverageLatencyMs);

        var integrity = await Kors("""{ "routingTableEntriesChecked": 10, "routingViolationsDetected": 1, "routingViolationsRemediated": 0, "routingTableConsistent": false, "integrityHash": "abc" }""")
            .ValidateRoutingIntegrityAsync("node-1");
        Assert.True(integrity.Success);
        Assert.False(integrity.RoutingTableConsistent);
        Assert.Equal("abc", integrity.IntegrityHash);
    }
}
