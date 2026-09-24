using System.Net;
using System.Text;
using System.Text.Json;
using CardManagementPortal.Module.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace CardManagementPortal.Module.Tests;

public sealed class OmegaFinalSourceBackedTests
{
    [Fact]
    public async Task DashboardReturnsKoreCardPayloadWithoutFabricatedFallback()
    {
        var expected = new DashboardData(
            "user-1",
            1,
            25.50m,
            100m,
            8m,
            2,
            3,
            [],
            []);
        var factory = new TestHttpClientFactory((_, request) => Json(expected));
        var service = new CardManagementPortalService(
            NullLogger<CardManagementPortalService>.Instance,
            factory,
            null!);

        var actual = await service.GetDashboardDataAsync("user-1");

        Assert.Equal(expected.UserId, actual.UserId);
        Assert.Equal(expected.TotalCards, actual.TotalCards);
        Assert.Equal(expected.TotalBalance, actual.TotalBalance);
        Assert.Equal(expected.TotalAvailableCredit, actual.TotalAvailableCredit);
        Assert.Equal(expected.TotalSpentThisMonth, actual.TotalSpentThisMonth);
        Assert.Equal(expected.PendingTransactions, actual.PendingTransactions);
        Assert.Equal(expected.UnreadNotifications, actual.UnreadNotifications);
        Assert.Empty(actual.Cards);
        Assert.Empty(actual.RecentTransactions);
        Assert.Equal("/api/cards/dashboard?userId=user-1", factory.Requests.Single().PathAndQuery);
    }

    [Fact]
    public async Task DashboardPropagatesUpstreamFailureInsteadOfReturningZeros()
    {
        var factory = new TestHttpClientFactory((_, _) =>
            new HttpResponseMessage(HttpStatusCode.ServiceUnavailable));
        var service = new CardManagementPortalService(
            NullLogger<CardManagementPortalService>.Instance,
            factory,
            null!);

        await Assert.ThrowsAsync<HttpRequestException>(() => service.GetDashboardDataAsync("user-1"));
    }

    [Fact]
    public async Task OmegaFinalHealthIsDegradedWhenAnyRequiredDependencyFails()
    {
        var factory = new TestHttpClientFactory((clientName, _) =>
            new HttpResponseMessage(clientName == "KoreAuditAPI"
                ? HttpStatusCode.ServiceUnavailable
                : HttpStatusCode.OK));
        var service = new OmegaFinalHealthService(
            factory,
            NullLogger<OmegaFinalHealthService>.Instance);

        var snapshot = await service.GetAsync("omniversal", TestContext.Current.CancellationToken);

        Assert.False(snapshot.Verified);
        Assert.Equal("degraded", snapshot.Status);
        Assert.Equal(5, snapshot.Dependencies.Count);
        Assert.Contains(snapshot.Dependencies, item => item.Name == "KoreAudit" && !item.Available);
    }

    [Fact]
    public async Task OmegaFinalHealthIsVerifiedOnlyWhenEveryDependencyPasses()
    {
        var factory = new TestHttpClientFactory((_, _) => new HttpResponseMessage(HttpStatusCode.OK));
        var service = new OmegaFinalHealthService(
            factory,
            NullLogger<OmegaFinalHealthService>.Instance);

        var snapshot = await service.GetAsync("payments", TestContext.Current.CancellationToken);

        Assert.True(snapshot.Verified);
        Assert.Equal("verified", snapshot.Status);
        Assert.All(snapshot.Dependencies, item => Assert.True(item.Available));
    }

    [Fact]
    public async Task EcosystemStatusNeverRepresentsConfiguredInventoryAsVerified()
    {
        var factory = new TestHttpClientFactory((clientName, _) =>
            new HttpResponseMessage(clientName == "SettlementAPI"
                ? HttpStatusCode.ServiceUnavailable
                : HttpStatusCode.OK));
        var service = IntegrationService(factory);

        var status = await service.GetEcosystemStatusAsync(TestContext.Current.CancellationToken);

        Assert.Equal("degraded", status.Status);
        Assert.Equal("UNVERIFIED", status.OrchestrationState);
        Assert.False(status.InventoryVerified);
        Assert.Equal("counts-are-configured-requirements-not-discovered-availability", status.EvidencePolicy);
    }

    [Fact]
    public async Task LickVariantValidationUsesLickApiCapabilityDiscovery()
    {
        var factory = new TestHttpClientFactory((_, _) => Json(new { variants = Array.Empty<string>() }));
        var service = IntegrationService(factory);

        var result = await service.ValidateAllLickVariantsAsync(
            "koreid-test",
            1,
            TestContext.Current.CancellationToken);

        Assert.False(result.Success);
        Assert.Contains(factory.Requests, request => request.AbsolutePath == "/api/capabilities/variants");
    }

    private static CardsKMAOmniversalIntegrationService IntegrationService(IHttpClientFactory factory) => new(
        NullLogger<CardsKMAOmniversalIntegrationService>.Instance,
        new TestLickSigner(),
        new TestAuditTrail(),
        factory);

    private static HttpResponseMessage Json<T>(T value) => new(HttpStatusCode.OK)
    {
        Content = new StringContent(JsonSerializer.Serialize(value), Encoding.UTF8, "application/json")
    };

    private sealed class TestHttpClientFactory : IHttpClientFactory
    {
        private readonly Func<string, HttpRequestMessage, HttpResponseMessage> _response;

        public TestHttpClientFactory(Func<string, HttpRequestMessage, HttpResponseMessage> response)
        {
            _response = response;
        }

        public List<Uri> Requests { get; } = [];

        public HttpClient CreateClient(string name) => new(new Handler(request =>
        {
            Requests.Add(request.RequestUri!);
            return _response(name, request);
        }))
        {
            BaseAddress = new Uri("https://test.korenet.cloud")
        };
    }

    private sealed class Handler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, HttpResponseMessage> _response;

        public Handler(Func<HttpRequestMessage, HttpResponseMessage> response)
        {
            _response = response;
        }

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) => Task.FromResult(_response(request));
    }

    private sealed class TestLickSigner : ILickSigner
    {
        public string Sign(string body, long ts) => $"signed:{body}:{ts}";
        public bool Verify(string body, long ts, string hexSignature) =>
            hexSignature == Sign(body, ts);
    }

    private sealed class TestAuditTrail : IAuditTrail
    {
        public Task LogAsync(string action, object data) => Task.CompletedTask;
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }
}