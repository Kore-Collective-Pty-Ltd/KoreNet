using System.Net;
using System.Text.Json;
using MessagingRail.Adapters.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace MessagingRail.Adapters.Module.Tests;

public sealed class GatewayHealthTests
{
    private sealed class Handler(Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> respond) : HttpMessageHandler
    {
        public List<string> Requests { get; } = [];
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            Requests.Add(request.RequestUri!.AbsoluteUri);
            return respond(request, cancellationToken);
        }
    }

    private sealed class Factory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }

    private static MessagingRailObApiGatewayService Service(HttpClient client, Dictionary<string, string?>? settings = null) =>
        new(new Factory(client), new ConfigurationBuilder().AddInMemoryCollection(settings ?? []).Build(),
            NullLogger<MessagingRailObApiGatewayService>.Instance);

    [Theory]
    [InlineData("PASA")]
    [InlineData("RTGS")]
    public async Task FailedConnectorNeverReportsHealthy(string rail)
    {
        using var handler = new Handler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.ServiceUnavailable)));
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync(rail, "health");
        Assert.Equal(HttpStatusCode.ServiceUnavailable, result.StatusCode);
        Assert.Single(handler.Requests);
        Assert.Equal("http://rtgs-connector.default.svc.cluster.local:8080/health/ready", handler.Requests[0]);
    }

    [Theory]
    [InlineData("{\"status\":\"ready\",\"ledger\":true,\"signer\":true}", true)]
    [InlineData("{\"status\":\"healthy\"}", false)]
    [InlineData("{\"status\":\"ready\",\"ledger\":false,\"signer\":true}", false)]
    [InlineData("<html>login</html>", false)]
    [InlineData("[]", false)]
    public async Task ConnectorReadinessRequiresTheRealContract(string body, bool ready)
    {
        using var handler = new Handler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent(body) }));
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "health?probe=1");
        Assert.Equal(ready ? HttpStatusCode.OK : HttpStatusCode.ServiceUnavailable, result.StatusCode);
        using var json = JsonDocument.Parse(result.Body);
        Assert.False(json.RootElement.GetProperty("bankConnectivityVerified").GetBoolean());
        Assert.Equal(ready, json.RootElement.GetProperty("connectorReady").GetBoolean());
    }

    [Fact]
    public async Task UnconfiguredOtherRailsCannotBorrowRtgsHealth()
    {
        using var handler = new Handler((_, _) => throw new InvalidOperationException("Unexpected request"));
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("FIX", "health");
        Assert.Equal(HttpStatusCode.ServiceUnavailable, result.StatusCode);
        Assert.Empty(handler.Requests);
    }

    [Fact]
    public async Task TransportFailureIsReportedWithoutLeakingExceptionDetails()
    {
        using var handler = new Handler((_, _) => throw new HttpRequestException("sensitive upstream detail"));
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("PASA", "health");
        Assert.Equal(HttpStatusCode.ServiceUnavailable, result.StatusCode);
        Assert.Contains("backend_transport_failure", result.Body);
        Assert.DoesNotContain("sensitive", result.Body);
    }

    [Fact]
    public async Task CallerCancellationPropagatesInsteadOfReturningFakeHealth()
    {
        using var cancellation = new CancellationTokenSource();
        using var handler = new Handler((_, _) => { cancellation.Cancel(); throw new OperationCanceledException(cancellation.Token); });
        using var client = new HttpClient(handler);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Service(client).ProxyGetAsync("RTGS", "health", cancellation.Token));
    }

    [Fact]
    public async Task TimeoutIsReportedAsUnavailable()
    {
        using var handler = new Handler((_, _) => throw new TaskCanceledException());
        using var client = new HttpClient(handler);
        var result = await Service(client).ProxyGetAsync("RTGS", "health");
        Assert.Equal(HttpStatusCode.ServiceUnavailable, result.StatusCode);
        Assert.Contains("backend_timeout", result.Body);
    }

    [Theory]
    [InlineData("{\"status\":\"healthy\"}", HttpStatusCode.OK)]
    [InlineData("{\"status\":\"healthy\",\"success\":false}", HttpStatusCode.ServiceUnavailable)]
    public async Task ConfiguredOtherRailChecksItsOwnBackend(string body, HttpStatusCode expected)
    {
        using var handler = new Handler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent(body) }));
        using var client = new HttpClient(handler);
        var result = await Service(client, new() { ["MessagingRails:FIX:UpstreamGatewayUrl"] = "https://fix.example.test" }).ProxyGetAsync("FIX", "health");
        Assert.Equal(expected, result.StatusCode);
        Assert.Equal("https://fix.example.test/health", Assert.Single(handler.Requests));
    }

    [Fact]
    public async Task ExplicitConnectorAddressOverridesNamespaceDefault()
    {
        using var handler = new Handler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        { Content = new StringContent("{\"status\":\"ready\",\"ledger\":true,\"signer\":true}") }));
        using var client = new HttpClient(handler);
        var result = await Service(client, new() { ["MessagingRails:InstitutionalRouting:RtgsConnectorBaseUrl"] = "http://connector.example.test:8080" }).ProxyGetAsync("SARB_RTGS", "health");
        Assert.Equal(HttpStatusCode.OK, result.StatusCode);
        Assert.Equal("http://connector.example.test:8080/health/ready", Assert.Single(handler.Requests));
    }

    [Theory]
    [InlineData("https://user:password@example.test")]
    [InlineData("http://kors/api/v1/gateway/messaging-rail/RTGS")]
    [InlineData("not-a-url")]
    public async Task InvalidConnectorConfigurationDoesNotFallBackSilently(string address)
    {
        using var handler = new Handler((_, _) => throw new InvalidOperationException("Must not send"));
        using var client = new HttpClient(handler);
        var result = await Service(client, new() { ["MessagingRails:InstitutionalRouting:RtgsConnectorBaseUrl"] = address }).ProxyGetAsync("RTGS", "health");
        Assert.Equal(HttpStatusCode.ServiceUnavailable, result.StatusCode);
        Assert.Empty(handler.Requests);
    }
}