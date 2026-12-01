using System.Text.Json.Nodes;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using KoreNow.Module.Controllers;
using KoreNow.Module.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNow.Module.Tests;

public class KoreNowSpecProviderTests : IDisposable
{
    private readonly string _root;

    private static readonly (string Name, string Yaml)[] Specs =
    {
        ("korenow/korenow-system.v8", "KoreNowSystem:\n  Version: '8.0.0-omniverse'\n  SystemMetrics:\n    Throughput: '1B TPS'\n"),
        ("korenow/banking-gateway-infrastructure.v8", "BankingGatewayInfrastructure:\n  GatewayLayers:\n    Tier-1 Core Gateway:\n      DissolutionFlows:\n        ApprovedUseCases: [Bankruptcy, Asset Liquidation, Escrow Dissolution]\n"),
        ("korenow/node-execution-map.v8", "declaredTotals:\n  totalNodes: 81777\n"),
        ("korenow/codex-dashboard.v8", "panels:\n  realTimeTPS:\n    label: TPS\n"),
        ("korenow/koreid-test-wallet.v8", "walletShape:\n  environment: test\n"),
        ("korenow/simulation-graphs.v8", "scenarios:\n  - id: s1\n    pathGraph: [{node: a, kind: origin}]\n    declaredResult: {totalTimeSeconds: 1.47}\n"),
        ("vaults/sovereign-vault-asset-allocation.v1", "allocations:\n  - symbol: BTC\n"),
        ("vaults/sovereign-vault-wallets.v1", "wallets:\n  - walletId: KORE-BTC-VT-01\n"),
        ("koreos/koreos-platform-spec.v1", "specId: KOREOS-PLATFORM-SPEC-001\n"),
        ("koresphere/project-koresphere-spec.v1", "specId: PROJECT-KORESPHERE-SPEC-001\n"),
        ("korenow/gateway-onboardings.v8", "onboardings:\n  - gatewayId: GW-V8-TEST-001\n"),
        ("settlement/settlement-authority.v1", "authorityId: SETTLEMENT-AUTHORITY-OMEGAFINAL\nbankLegacySystemAuthority:\n  defaultRule: REVOKED\n"),
    };

    public KoreNowSpecProviderTests()
    {
        _root = Path.Combine(Path.GetTempPath(), "korenow-specs-" + Guid.NewGuid().ToString("N"));
        foreach (var (name, yaml) in Specs)
        {
            var file = Path.Combine(_root, name + ".yaml");
            Directory.CreateDirectory(Path.GetDirectoryName(file)!);
            File.WriteAllText(file, yaml);
        }
    }

    public void Dispose() => Directory.Delete(_root, recursive: true);

    private KoreNowSpecProvider Provider(string? specPath = null)
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["KoreNow:SpecPath"] = specPath ?? _root
            })
            .Build();
        var env = new Mock<IHostEnvironment>();
        env.SetupGet(e => e.ContentRootPath).Returns(_root);
        return new KoreNowSpecProvider(config, env.Object,
            NullLogger<KoreNowSpecProvider>.Instance);
    }

    [Fact]
    public void LoadsAllRequiredSpecs()
    {
        var provider = Provider();
        Assert.True(provider.IsAvailable);
        Assert.Empty(provider.Errors);
        Assert.Equal(12, provider.LoadedSpecs.Count);
    }

    [Fact]
    public void GetSection_WalksDottedPath()
    {
        var provider = Provider();
        var node = provider.GetSection("korenow/korenow-system.v8", "KoreNowSystem.SystemMetrics.Throughput");
        Assert.Equal("1B TPS", node?.GetValue<string>());
    }

    [Fact]
    public void GetSection_MissingPath_ReturnsNull()
    {
        var provider = Provider();
        Assert.Null(provider.GetSection("korenow/korenow-system.v8", "KoreNowSystem.DoesNotExist"));
    }

    [Fact]
    public void MissingSpec_FailsClosed()
    {
        var empty = Path.Combine(_root, "empty");
        Directory.CreateDirectory(empty);
        var provider = Provider(empty);
        Assert.False(provider.IsAvailable);
        Assert.NotEmpty(provider.Errors);
        Assert.Null(provider.GetSpec("korenow/korenow-system.v8"));
    }

    [Fact]
    public void CorruptSpec_FailsClosed()
    {
        File.WriteAllText(Path.Combine(_root, "korenow", "korenow-system.v8.yaml"),
            ":\n  - not: [valid\n");
        var provider = Provider();
        Assert.False(provider.IsAvailable);
        Assert.NotEmpty(provider.Errors);
    }
}

public class LickRequestAuthTests
{
    private static HttpRequest SignedRequest(Mock<ILickSigner> lick, string? ts, string? sig)
    {
        var context = new DefaultHttpContext();
        if (ts != null) context.Request.Headers["x-lick-ts"] = ts;
        if (sig != null) context.Request.Headers["x-lick-sig"] = sig;
        return context.Request;
    }

    [Fact]
    public async Task MissingHeaders_Returns401_AndAuditsFailure()
    {
        var lick = new Mock<ILickSigner>();
        var audit = new Mock<IAuditTrail>();
        var auth = new LickRequestAuth(lick.Object, audit.Object);

        var result = await auth.RequireAsync(SignedRequest(lick, null, null), string.Empty, "test.scope");

        var unauthorized = Assert.IsType<UnauthorizedObjectResult>(result);
        Assert.Equal(401, unauthorized.StatusCode);
        audit.Verify(a => a.LogAsync("KoreNow.V8LickAuthFailed", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task InvalidSignature_Returns401()
    {
        var lick = new Mock<ILickSigner>();
        lick.Setup(l => l.Verify(It.IsAny<string>(), It.IsAny<long>(), It.IsAny<string>())).Returns(false);
        var audit = new Mock<IAuditTrail>();
        var auth = new LickRequestAuth(lick.Object, audit.Object);

        var result = await auth.RequireAsync(SignedRequest(lick, "12345", "badsig"), "body", "test.scope");

        Assert.IsType<UnauthorizedObjectResult>(result);
    }

    [Fact]
    public async Task ValidSignature_ReturnsNull_AndAuditsSuccess()
    {
        var lick = new Mock<ILickSigner>();
        lick.Setup(l => l.Verify("body", 12345, "goodsig")).Returns(true);
        var audit = new Mock<IAuditTrail>();
        var auth = new LickRequestAuth(lick.Object, audit.Object);

        var result = await auth.RequireAsync(SignedRequest(lick, "12345", "goodsig"), "body", "test.scope");

        Assert.Null(result);
        audit.Verify(a => a.LogAsync("KoreNow.V8LickAuthSucceeded", It.IsAny<object>()), Times.Once);
    }
}

public class V8ComplianceServiceTests
{
    private sealed class StubHandler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, HttpResponseMessage> _responder;
        public StubHandler(Func<HttpRequestMessage, HttpResponseMessage> responder) => _responder = responder;
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct) =>
            Task.FromResult(_responder(request));
    }

    private static IHttpClientFactory Factory(HttpMessageHandler handler)
    {
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(f => f.CreateClient("KoreNowSettlement"))
            .Returns(new HttpClient(handler));
        return factory.Object;
    }

    [Fact]
    public async Task CheckAsync_AllPhasesPass_ReturnsPassed()
    {
        var service = new V8ComplianceService(
            Factory(new StubHandler(_ => new HttpResponseMessage(System.Net.HttpStatusCode.OK))),
            Mock.Of<IAuditTrail>(),
            NullLogger<V8ComplianceService>.Instance);

        var result = await service.CheckAsync(new V8ComplianceCheckRequest { Subject = "subj" }, "corr-1");

        Assert.True(result.Passed);
        Assert.Equal(4, result.Phases.Count);
        Assert.Equal("corr-1", result.CorrelationId);
    }

    [Fact]
    public async Task CheckAsync_UnreachablePhase_FailsClosed()
    {
        var service = new V8ComplianceService(
            Factory(new StubHandler(_ => throw new HttpRequestException("unreachable"))),
            Mock.Of<IAuditTrail>(),
            NullLogger<V8ComplianceService>.Instance);

        var result = await service.CheckAsync(new V8ComplianceCheckRequest { Subject = "subj" }, null);

        Assert.False(result.Passed);
        Assert.All(result.Phases.Values, passed => Assert.False(passed));
        Assert.NotEmpty(result.PhaseDetails);
    }

    [Fact]
    public async Task CheckAsync_OnePhaseRejects_NotPassed()
    {
        var service = new V8ComplianceService(
            Factory(new StubHandler(req => new HttpResponseMessage(
                req.RequestUri!.AbsolutePath.Contains("sanctions")
                    ? System.Net.HttpStatusCode.Forbidden
                    : System.Net.HttpStatusCode.OK))),
            Mock.Of<IAuditTrail>(),
            NullLogger<V8ComplianceService>.Instance);

        var result = await service.CheckAsync(new V8ComplianceCheckRequest { Subject = "subj" }, null);

        Assert.False(result.Passed);
        Assert.False(result.Phases["sanctions-screening"]);
    }
}

public class V8KoreIdControllerTests
{
    private static JsonNode SpecNode() => JsonNode.Parse("{\"walletShape\":{}}")!;

    private static V8KoreIdController Controller(Mock<IAuditTrail>? audit = null)
    {
        var specs = new Mock<IKoreNowSpecProvider>();
        specs.Setup(s => s.GetSpec("korenow/koreid-test-wallet.v8")).Returns(SpecNode());
        var controller = new V8KoreIdController(specs.Object, (audit ?? new Mock<IAuditTrail>()).Object);
        controller.ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() };
        return controller;
    }

    [Fact]
    public async Task Generate_TestWallet_StampedTestOnly()
    {
        var audit = new Mock<IAuditTrail>();
        var result = await Controller(audit).Generate() as OkObjectResult;

        Assert.NotNull(result);
        var json = System.Text.Json.JsonSerializer.Serialize(result!.Value);
        using var doc = System.Text.Json.JsonDocument.Parse(json);
        var wallet = doc.RootElement.GetProperty("data");
        Assert.Equal("test", wallet.GetProperty("environment").GetString());
        Assert.False(wallet.GetProperty("validForSettlement").GetBoolean());
        Assert.StartsWith("KORE-TEST-", wallet.GetProperty("KoreID").GetString());
        Assert.StartsWith("0x", wallet.GetProperty("Wallets").GetProperty("Main").GetString());
        audit.Verify(a => a.LogAsync("KoreNow.V8TestWalletGenerated", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task Generate_MissingSpec_503()
    {
        var specs = new Mock<IKoreNowSpecProvider>();
        specs.Setup(s => s.GetSpec(It.IsAny<string>())).Returns((JsonNode?)null);
        var controller = new V8KoreIdController(specs.Object, Mock.Of<IAuditTrail>());
        controller.ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() };

        var result = await controller.Generate() as ObjectResult;
        Assert.Equal(503, result!.StatusCode);
    }
}

public class V8GatewayControllerTests
{
    private static V8GatewayController Controller(
        Mock<IKoreNowSpecProvider>? specs = null,
        Mock<IKoreNowSwiftUniversalSettlementService>? settlement = null,
        Mock<IV8ComplianceService>? compliance = null,
        Mock<IV8GatewayRailsService>? rails = null,
        Mock<ILickSigner>? lick = null,
        Mock<IAuditTrail>? audit = null)
    {
        var s = specs ?? new Mock<IKoreNowSpecProvider>();
        var st = settlement ?? new Mock<IKoreNowSwiftUniversalSettlementService>();
        var c = compliance ?? new Mock<IV8ComplianceService>();
        var r = rails ?? new Mock<IV8GatewayRailsService>();
        var l = lick ?? new Mock<ILickSigner>();
        var a = audit ?? new Mock<IAuditTrail>();

        var controller = new V8GatewayController(
            s.Object, st.Object, c.Object, r.Object,
            new LickRequestAuth(l.Object, a.Object), a.Object);
        controller.ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() };
        return controller;
    }

    [Fact]
    public async Task Transfer_Unsigned_Returns401_NeverReachesEngine()
    {
        var settlement = new Mock<IKoreNowSwiftUniversalSettlementService>();
        var controller = Controller(settlement: settlement);
        controller.Request.Body = new MemoryStream(
            System.Text.Encoding.UTF8.GetBytes("{\"amount\":1}"));

        var result = await controller.Transfer(CancellationToken.None);

        Assert.IsType<UnauthorizedObjectResult>(result);
        settlement.Verify(s => s.ExecuteSwiftSettlementAsync(
            It.IsAny<KoreNowSwiftSettlementRequest>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task Onboard_MissingInstitution_400()
    {
        var lick = new Mock<ILickSigner>();
        lick.Setup(l => l.Verify(It.IsAny<string>(), It.IsAny<long>(), It.IsAny<string>())).Returns(true);
        var controller = Controller(lick: lick);
        controller.Request.Headers["x-lick-ts"] = "1";
        controller.Request.Headers["x-lick-sig"] = "sig";
        controller.Request.Body = new MemoryStream(
            System.Text.Encoding.UTF8.GetBytes("{\"bic\":\"DEUTDEFF\",\"rails\":[\"SWIFT\"]}"));

        var result = await controller.Onboard(CancellationToken.None);
        Assert.IsType<BadRequestObjectResult>(result);
    }
}
