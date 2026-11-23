using System.Net;
using System.Text;
using System.Text.Json;
using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Infrastructure.Services;
using Xunit;

namespace OmegaOmega.KoreNet.Tests;

public class QuestHyperledgerQuantumTests
{
    private sealed class StubHandler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, HttpResponseMessage> _responder;

        public StubHandler(Func<HttpRequestMessage, HttpResponseMessage> responder) => _responder = responder;

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
            => Task.FromResult(_responder(request));

        public static HttpResponseMessage Json(object body, HttpStatusCode code = HttpStatusCode.OK) =>
            new(code)
            {
                Content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "application/json"),
            };
    }

    private static ApiQuestHyperledgerQuantumService Service(HttpMessageHandler handler)
        => new(httpClient: new HttpClient(handler));

    [Fact]
    public async Task GetStateAsync_returns_spec_registry_when_backend_serves_it()
    {
        var svc = Service(new StubHandler(req =>
        {
            var path = req.RequestUri!.AbsolutePath;
            if (path.EndsWith("/quest-hyperledger/liquidity-map", StringComparison.Ordinal))
                return StubHandler.Json(new
                {
                    pools = new { crypto = new[] { "BTC", "KORE" }, fiat = new[] { "USD" } },
                    declaredDepth = "$1.2T_TVL",
                    assetClasses = new[] { "crypto", "fiat" },
                    note = "declared",
                });
            if (path.EndsWith("/quest-hyperledger/rails", StringComparison.Ordinal))
                return StubHandler.Json(new
                {
                    traditional = new[] { "SWIFT" },
                    digital = new[] { "WISE" },
                    blockchain = new[] { "KorePayX" },
                });
            if (path.EndsWith("/quest-hyperledger/insurance", StringComparison.Ordinal))
                return StubHandler.Json(new
                {
                    provider = "Lloyd's of London",
                    policy = "QUEST-GLOBAL-INSURANCE-2024",
                    coverage = new { transactionFailure = "$50B_AGGREGATE" },
                    claims = new { automatedPayout = "INSTANT_AI_REVIEW" },
                });
            if (path.EndsWith("/quest-hyperledger/compliance", StringComparison.Ordinal))
                return StubHandler.Json(new
                {
                    preTrade = new[] { "KoreID_5.0" },
                    postTrade = new[] { "TRAVEL_RULE_ENGINE" },
                    reporting = new[] { "FINCEN" },
                });
            if (path.EndsWith("/quest-hyperledger/smart-contracts", StringComparison.Ordinal))
                return StubHandler.Json(new
                {
                    type = "Quantum-Resistant",
                    features = new[] { "AUTO_SETTLEMENT" },
                    security = "ZK-SNARKS_PROOF",
                });
            if (path.EndsWith("/quest-hyperledger/dashboard-features", StringComparison.Ordinal))
                return StubHandler.Json(new
                {
                    features = new[] { "REAL_TIME_LIQUIDITY_MAP" },
                    access = new[] { "WEB", "API" },
                });
            if (path.EndsWith("/quest-hyperledger/deployment", StringComparison.Ordinal))
                return StubHandler.Json(new
                {
                    phase = "GLOBAL_SCALE",
                    exchanges = new[] { "BINANCE" },
                    banks = new[] { "HSBC" },
                    sovereign = new[] { "ECB" },
                });
            return new HttpResponseMessage(HttpStatusCode.NotFound);
        }));

        var state = await svc.GetStateAsync();

        Assert.True(state.Available);
        Assert.Null(state.Error);
        Assert.Equal("$1.2T_TVL", state.LiquidityMap!.DeclaredDepth);
        Assert.Contains("KorePayX", state.Rails!.Blockchain);
        Assert.Equal("Lloyd's of London", state.Insurance!.Provider);
        Assert.Contains("FINCEN", state.Compliance!.Reporting);
        Assert.Equal("ZK-SNARKS_PROOF", state.SmartContracts!.Security);
        Assert.Contains("GLOBAL_SCALE", state.Deployment!.Phase);
    }

    [Fact]
    public async Task GetStateAsync_reports_unavailable_instead_of_fabricating()
    {
        var svc = Service(new StubHandler(_ =>
            new HttpResponseMessage(HttpStatusCode.ServiceUnavailable)));

        var state = await svc.GetStateAsync();

        Assert.False(state.Available);
        Assert.NotNull(state.Error);
        Assert.Null(state.LiquidityMap);
    }

    [Fact]
    public async Task ConvertAsync_surfaces_rate_feed_unavailable()
    {
        var svc = Service(new StubHandler(req =>
        {
            Assert.Equal(HttpMethod.Post, req.Method);
            return StubHandler.Json(new
            {
                status = "RATE_FEED_UNAVAILABLE",
                from = "USD",
                to = "EUR",
                amount = 100m,
                correlationId = "QHQ-TEST",
                reason = "No declared FX rate for this pair.",
            }, HttpStatusCode.ServiceUnavailable);
        }));

        var quote = await svc.ConvertAsync(100m, "USD", "EUR");

        Assert.NotNull(quote);
        Assert.Equal("RATE_FEED_UNAVAILABLE", quote!.Status);
        Assert.Equal("QHQ-TEST", quote.CorrelationId);
    }

    [Fact]
    public async Task GetDiagnosticsAsync_maps_check_results()
    {
        var svc = Service(new StubHandler(_ => StubHandler.Json(new
        {
            correlationId = "QHQ-DIAG",
            overall = "PASS",
            failureCount = 0,
            timestampUtc = "2026-11-01T00:00:00Z",
            checks = new[]
            {
                new { check = "payment_rails", result = "PASS", detail = "declared", recommendedAction = (string?)null },
            },
        })));

        var diag = await svc.GetDiagnosticsAsync();

        Assert.NotNull(diag);
        Assert.Equal("PASS", diag!.Overall);
        Assert.Single(diag.Checks);
        Assert.Equal("payment_rails", diag.Checks[0].Check);
    }
}
