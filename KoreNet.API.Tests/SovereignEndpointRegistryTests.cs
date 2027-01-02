using System.Net;
using KoreNet.API.Services.Gateway;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class SovereignEndpointRegistryTests
{
    private static string Hub(params string[] servers)
        => $$"""{"version":"t","servers":[{{string.Join(',', servers)}}]}""";

    private static string Entry(string key, string extra = "", string url = "https://mcp-x.korenet.cloud/mcp", string kind = "Mcp")
        => $$"""{"key":"{{key}}","kind":"{{kind}}","tier":"Read","deployed":true,"baseUrlEnvVar":"MCP_X_URL","defaultBaseUrl":"{{url}}"{{extra}}}""";

    [Fact]
    public void EmbeddedRegistry_HasFullCatalogueParityWithoutRetiredEntries()
    {
        var advertised = SovereignEndpointRegistry.Endpoints
            .Where(e => e.Kind is SovereignSurfaceKind.Mcp or SovereignSurfaceKind.ControlPlane)
            .ToList();

        Assert.Equal(45, advertised.Count);
        Assert.Null(SovereignEndpointRegistry.Find("postgres"));
        Assert.Equal("sql", SovereignEndpointRegistry.ReplacementFor("postgres"));
        Assert.Null(SovereignEndpointRegistry.Find("kore-library"));
        foreach (var key in new[] { "sql", "verification", "skills", "testing", "genesis", "economic-brain",
                     "simulation", "kalef", "mqsga", "sovereign-gateway", "korepay", "ledger", "korevaults", "flashloan" })
        {
            var endpoint = SovereignEndpointRegistry.Find(key);
            Assert.NotNull(endpoint);
            Assert.False(endpoint.ApiInvoke, $"{key} must not gain API invoke by being catalogued");
        }
        foreach (var endpoint in SovereignEndpointRegistry.Endpoints)
            Assert.Null(SovereignEndpointUrlPolicy.Validate(endpoint.DefaultBaseUrl, endpoint.Kind));
    }

    [Fact]
    public void Digest_MatchesTheGatewayGeneratedRegistry()
    {
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        while (root is not null && !File.Exists(Path.Combine(root.FullName, "config", "fleet", "mcp-hub.json")))
            root = root.Parent;
        Assert.NotNull(root);

        var generated = File.ReadAllText(Path.Combine(root.FullName,
            "Tools", "mcp-sovereign-gateway-server", "src", "generated", "hubRegistry.ts"));
        Assert.Contains($"HUB_REGISTRY_DIGEST = '{SovereignEndpointRegistry.Digest}'", generated);
    }

    [Fact]
    public void Digest_IsIndependentOfLineEndings()
    {
        var lf = Hub(Entry("a")).Replace("[", "[\n");
        Assert.Equal(SovereignRegistry.Parse(lf).Digest, SovereignRegistry.Parse(lf.Replace("\n", "\r\n")).Digest);
    }

    [Theory]
    [InlineData("duplicate key")]
    [InlineData("retired entries must not be deployed")]
    [InlineData("is not a deployed endpoint")]
    [InlineData("apiInvoke is only valid for Mcp")]
    [InlineData("outside the sovereign egress allow-list")]
    public void Parse_RejectsInvalidConfiguration(string expected)
    {
        var json = expected switch
        {
            "duplicate key" => Hub(Entry("a"), Entry("a")),
            "retired entries must not be deployed" => Hub(Entry("a"), Entry("b", ",\"retired\":true,\"replacedBy\":\"a\"")),
            "is not a deployed endpoint" => Hub(Entry("a"),
                """{"key":"b","kind":"Mcp","tier":"Read","deployed":false,"retired":true,"replacedBy":"c"}"""),
            "apiInvoke is only valid for Mcp" => Hub(Entry("a", ",\"apiInvoke\":true", kind: "ControlPlane")),
            _ => Hub(Entry("a", url: "https://attacker.example/mcp")),
        };

        var error = Assert.Throws<InvalidOperationException>(() => SovereignRegistry.Parse(json));
        Assert.Contains(expected, error.Message);
    }

    [Theory]
    [InlineData("http://169.254.169.254/latest", SovereignSurfaceKind.Mcp)]
    [InlineData("http://mcp-x.korenet.cloud/mcp", SovereignSurfaceKind.Mcp)]
    [InlineData("https://korenet.cloud.attacker.example", SovereignSurfaceKind.Mcp)]
    [InlineData("https://user@mcp-x.korenet.cloud/mcp", SovereignSurfaceKind.Mcp)]
    [InlineData("http://127.0.0.1:8080", SovereignSurfaceKind.ControlPlane)]
    [InlineData("file:///etc/passwd", SovereignSurfaceKind.Mcp)]
    public void UrlPolicy_RejectsUnauthorisedTargets(string url, SovereignSurfaceKind kind)
        => Assert.NotNull(SovereignEndpointUrlPolicy.Validate(url, kind));

    [Fact]
    public void UrlPolicy_PermitsMcpSidecarLoopback()
        => Assert.Null(SovereignEndpointUrlPolicy.Validate("http://127.0.0.1:9091/mcp", SovereignSurfaceKind.Mcp));

    [Fact]
    public async Task CatalogueOnlyEntry_IsDeniedWhenCallerOmitsTheKind()
    {
        var calls = 0;
        var result = await Service(() => calls++).PostAsync("kalef", string.Empty, "{}", "corr", CancellationToken.None);

        Assert.Equal(403, result.StatusCode);
        Assert.Equal(0, calls);
    }

    [Theory]
    [InlineData("retired")]
    [InlineData("apiInvoke")]
    public void Parse_RejectsNonBooleanFlags(string flag)
    {
        var json = Hub(Entry("a", $",\"{flag}\":\"true\""));

        var error = Assert.Throws<InvalidOperationException>(() => SovereignRegistry.Parse(json));
        Assert.Contains($"{flag} must be a boolean", error.Message);
    }

    [Fact]
    public void StatusUrl_ProbesTheOriginOfMcpTransports()
    {
        var genesis = SovereignEndpointRegistry.Find("genesis")!;
        Assert.Equal("http://mcp-genesis.korenet-copilot.svc.cluster.local:8080/readyz",
            genesis.StatusUrl(genesis.DefaultBaseUrl));
    }

    [Theory]
    [InlineData("sql", "discovery only")]
    [InlineData("postgres", "retired")]
    public async Task Invoke_DeniedWithoutReachingTheNetwork(string key, string reason)
    {
        var calls = 0;
        var result = await Service(() => calls++).PostAsync(
            key, string.Empty, "{}", "corr", CancellationToken.None, SovereignSurfaceKind.Mcp);

        Assert.Equal(403, result.StatusCode);
        Assert.Contains(reason, result.Error);
        Assert.Equal(0, calls);
    }

    [Fact]
    public async Task EnvironmentOverride_OutsideAllowList_FailsClosed()
    {
        var calls = 0;
        Environment.SetEnvironmentVariable("MCP_DEVIN_URL", "http://169.254.169.254");
        try
        {
            var result = await Service(() => calls++).PostAsync(
                "devin", string.Empty, "{}", "corr", CancellationToken.None, SovereignSurfaceKind.Mcp);

            Assert.False(result.Ok);
            Assert.Equal(403, result.StatusCode);
            Assert.Equal(0, calls);
        }
        finally
        {
            Environment.SetEnvironmentVariable("MCP_DEVIN_URL", null);
        }
    }

    private static SovereignGatewayService Service(Action onSend)
        => new(new Factory(new Handler(onSend)), NullLogger<SovereignGatewayService>.Instance);

    private sealed class Factory(HttpMessageHandler handler) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => new(handler, disposeHandler: false);
    }

    private sealed class Handler(Action onSend) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            onSend();
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent("{}") });
        }
    }
}
