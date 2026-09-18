using Common.Fabric.Audit;
using Common.Fabric.Security;
using System.Net;
using System.Text.Json;
using CoreBanking.Connectors.Module;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using FluentAssertions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

/// <summary>
/// Every connector constructor throws when its gateway URL is absent, so registration
/// is gated on configuration. These tests pin that gate: an unconfigured connector must
/// stay out of the container rather than break resolution for the configured ones.
/// </summary>
public class CoreBankingConnectorRegistrationTests
{
    [Theory]
    [InlineData("health")]
    [InlineData("api/v1/transactions/unknown/status")]
    [InlineData("api/v1/transactions/unknown/artifacts")]
    [InlineData("api/v1/nostro/unknown")]
    public async Task MissingProviderNeverFabricatesFinancialEvidence(string path)
    {
        var factory = new Mock<IHttpClientFactory>(MockBehavior.Strict);
        var service = new ConnectorObApiGatewayService(
            factory.Object, ConfigurationWith(),
            NullLogger<ConnectorObApiGatewayService>.Instance,
            Mock.Of<IConnectorInstitutionalCatalog>());

        var result = await service.ProxyGetAsync("TEST_CONNECTOR", path);

        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        using var json = JsonDocument.Parse(result.Body);
        json.RootElement.GetProperty("success").GetBoolean().Should().BeFalse();
        json.RootElement.GetProperty("code").GetString().Should().Be("COREBANKING-EVIDENCE-UNAVAILABLE");
        json.RootElement.GetProperty("correlationId").GetString().Should().NotBeNullOrWhiteSpace();
        result.Body.Should().NotContain("POSTED");
        factory.VerifyNoOtherCalls();
    }

    private const string AvaloqGatewayKey = "CoreBanking:Avaloq:GatewayUrl";
    private sealed class ProviderHandler(Func<CancellationToken, Task<HttpResponseMessage>> respond) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
            => respond(cancellationToken);
    }

    private static ConnectorObApiGatewayService WithProvider(HttpClient client)
    {
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(instance => instance.CreateClient(nameof(ConnectorObApiGatewayService))).Returns(client);
        return new ConnectorObApiGatewayService(factory.Object,
            ConfigurationWith(("CoreBanking:TEST_CONNECTOR:UpstreamGatewayUrl", "https://provider.example.invalid")),
            NullLogger<ConnectorObApiGatewayService>.Instance);
    }

    [Theory]
    [InlineData("health", "<html>Login</html>")]
    [InlineData("health", "{\"status\":\"unhealthy\"}")]
    [InlineData("health", "{\"status\":\"healthy\",\"success\":false}")]
    [InlineData("health", "{\"status\":\"healthy\",\"Status\":\"unhealthy\"}")]
    [InlineData("health", "{\"status\":\"healthy\",\"success\":true,\"Success\":false}")]
    [InlineData("api/v1/transactions/TX-1/status", "true")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"TX-1\",\"postingState\":\"POSTED\",\"postedAmount\":\"NaN\"}")]
    [InlineData("api/v1/transactions/TX-1/artifacts", "[{\"artifactId\":\"ART-1\",\"artifactType\":\"CREDIT_ADVICE\",\"transactionId\":\"TX-1\",\"retrievedAt\":\"2026-09-12T00:00:00Z\",\"content\":\"not base64!\"}]")]
    [InlineData("api/v1/transactions/TX-1/artifacts", "[{\"artifactId\":\"ART-1\",\"artifactType\":\"CREDIT_ADVICE\",\"transactionId\":\"OTHER\",\"retrievedAt\":\"2026-09-12T00:00:00Z\",\"content\":\"dGVzdA==\"}]")]
    [InlineData("api/v1/accounts/discover", "null")]
    [InlineData("api/v1/accounts/discover", "[{}]")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"OTHER\",\"postingState\":\"POSTED\"}")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"TX-1\",\"postingState\":\"invented\"}")]
    [InlineData("api/v1/transactions/TX-1/artifacts", "[{}]")]
    [InlineData("api/v1/accounts/ACCOUNT-1/balance", "{\"success\":true,\"accountId\":\"ACCOUNT-1\"}")]
    [InlineData("api/v1/accounts/ACCOUNT-1/transactions", "[{}]")]
    [InlineData("api/v1/nostro/ACCOUNT-1", "{\"success\":true}")]
    public async Task InvalidProviderPayloadNeverBecomesEvidence(string path, string body)
    {
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body)
        })));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", path);
        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        result.Body.Should().Contain("COREBANKING-EVIDENCE-UNAVAILABLE");
    }

    [Theory]
    [InlineData("health", "{\"status\":\"healthy\"}")]
    [InlineData("api/v1/accounts/discover", "[]")]
    [InlineData("api/v1/accounts/discover", "[{\"AccountId\":\"ACCOUNT-1\",\"AccountNumber\":\"TEST-ACCOUNT\",\"AccountType\":\"CURRENT\",\"Currency\":\"USD\",\"Status\":\"ACTIVE\"}]")]
    [InlineData("api/v1/accounts/ACCOUNT-1/transactions", "[{\"transactionId\":\"TX-1\",\"accountId\":\"ACCOUNT-1\",\"transactionType\":\"CREDIT\",\"amount\":123.45,\"currency\":\"USD\",\"valueDate\":\"2026-09-12T00:00:00Z\",\"bookingDate\":\"2026-09-12T00:00:00Z\",\"postingStatus\":\"PENDING\"}]")]
    [InlineData("api/v1/accounts/ACCOUNT-1/transactions", "[]")]
    [InlineData("api/v1/transactions/TX-1/artifacts", "[]")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":true,\"transactionId\":\"TX-1\",\"postingState\":\"PENDING\"}")]
    [InlineData("api/v1/transactions/TX-1/status", "{\"success\":false,\"transactionId\":\"TX-1\",\"postingState\":\"UNKNOWN\",\"errorMessage\":\"No record\"}")]
    [InlineData("api/v1/accounts/ACCOUNT-1/balance", "{\"success\":true,\"accountId\":\"ACCOUNT-1\",\"bookBalance\":0,\"availableBalance\":12.34,\"currency\":\"USD\",\"asOfDate\":\"2026-09-12T00:00:00Z\",\"lastUpdated\":\"2026-09-12T00:00:00Z\"}")]
    [InlineData("api/v1/nostro/ACCOUNT-1", "{\"success\":true,\"nostroAccountId\":\"ACCOUNT-1\",\"openingBalance\":0,\"closingBalance\":12.34,\"currency\":\"USD\",\"asOfDate\":\"2026-09-12T00:00:00Z\"}")]
    [InlineData("api/v1/transactions/TX-1/artifacts?type=CREDIT_ADVICE", "[{\"artifactId\":\"ART-1\",\"artifactType\":\"CREDIT_ADVICE\",\"transactionId\":\"TX-1\",\"retrievedAt\":\"2026-09-12T00:00:00Z\",\"content\":\"dGVzdA==\"}]")]
    public async Task ValidProviderReadIsPreserved(string path, string body)
    {
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body)
        })));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", path);
        result.StatusCode.Should().Be(HttpStatusCode.OK);
        result.Body.Should().Be(body);
    }

    [Fact]
    public async Task ProviderOutageReturnsUnavailable()
    {
        using var client = new HttpClient(new ProviderHandler(_ => throw new HttpRequestException("provider unavailable")));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "api/v1/transactions/TX-1/status");
        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
    }

    [Theory]
    [InlineData(HttpStatusCode.Unauthorized)]
    [InlineData(HttpStatusCode.Forbidden)]
    [InlineData(HttpStatusCode.InternalServerError)]
    public async Task ProviderHttpFailureNeverUsesSyntheticEvidence(HttpStatusCode status)
    {
        using var client = new HttpClient(new ProviderHandler(_ => Task.FromResult(new HttpResponseMessage(status)
        {
            Content = new StringContent("private provider diagnostics")
        })));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "api/v1/transactions/TX-1/status");
        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
        result.Body.Should().NotContain("private provider diagnostics");
    }

    [Fact]
    public async Task ProviderTimeoutIsUnavailableRatherThanCallerCancellation()
    {
        using var client = new HttpClient(new ProviderHandler(_ => throw new TaskCanceledException("provider timed out")));
        var result = await WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health");
        result.StatusCode.Should().Be(HttpStatusCode.ServiceUnavailable);
    }

    [Fact]
    public async Task CallerCancellationDoesNotReturnFallback()
    {
        using var cancellation = new CancellationTokenSource();
        using var client = new HttpClient(new ProviderHandler(token =>
        {
            cancellation.Cancel();
            token.ThrowIfCancellationRequested();
            throw new InvalidOperationException("Expected cancellation");
        }));
        var act = () => WithProvider(client).ProxyGetAsync("TEST_CONNECTOR", "health", cancellation.Token);
        await act.Should().ThrowAsync<OperationCanceledException>();
    }

    [Fact]
    public async Task MissingProviderStillReadsActualCatalogBalance()
    {
        var catalog = new Mock<IConnectorInstitutionalCatalog>(MockBehavior.Strict);
        var balance = new LedgerStateResult(true, "ACCOUNT-1", 123.45m, 100m, null, null,
            "USD", new DateTime(2026, 9, 12), new DateTime(2026, 9, 12));
        catalog.Setup(instance => instance.GetLedgerStateAsync("ACCOUNT-1", null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(balance);
        var service = new ConnectorObApiGatewayService(Mock.Of<IHttpClientFactory>(), ConfigurationWith(),
            NullLogger<ConnectorObApiGatewayService>.Instance, catalog.Object);

        var result = await service.ProxyGetAsync("TEST_CONNECTOR", "api/v1/accounts/ACCOUNT-1/balance");

        result.StatusCode.Should().Be(HttpStatusCode.OK);
        using var document = JsonDocument.Parse(result.Body);
        document.RootElement.GetProperty("bookBalance").GetDecimal().Should().Be(123.45m);
        catalog.Verify(instance => instance.GetLedgerStateAsync("ACCOUNT-1", null, It.IsAny<CancellationToken>()), Times.Once);
        catalog.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task AlreadyCancelledReadDoesNotAccessCatalog()
    {
        var catalog = new Mock<IConnectorInstitutionalCatalog>(MockBehavior.Strict);
        var service = new ConnectorObApiGatewayService(Mock.Of<IHttpClientFactory>(), ConfigurationWith(),
            NullLogger<ConnectorObApiGatewayService>.Instance, catalog.Object);
        var act = () => service.ProxyGetAsync("TEST_CONNECTOR", "api/v1/accounts/ACCOUNT-1/balance", new CancellationToken(true));
        await act.Should().ThrowAsync<OperationCanceledException>();
        catalog.VerifyNoOtherCalls();
    }

    private const string TcsBancsGatewayKey = "CoreBanking:TCSBaNCS:GatewayUrl";

    private static IConfiguration ConfigurationWith(params (string Key, string Value)[] settings)
        => new ConfigurationBuilder()
            .AddInMemoryCollection(settings.Select(s => new KeyValuePair<string, string?>(s.Key, s.Value)))
            .Build();

    private static ServiceProvider BuildProvider(IConfiguration configuration)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSingleton(configuration);
        services.AddSingleton(Mock.Of<IAuditTrail>());
        services.AddSingleton(Mock.Of<ILickSigner>());
        services.AddCoreBankingConnectors(configuration);
        return services.BuildServiceProvider();
    }

    [Fact]
    public void NoConfiguredGateways_ResolvesEmptyRatherThanThrowing()
    {
        using var provider = BuildProvider(ConfigurationWith());

        var connectors = provider.GetServices<ICoreBankingConnector>();

        connectors.Should().BeEmpty();
    }

    [Fact]
    public void ConfiguredGateway_MakesThatConnectorResolvable()
    {
        var configuration = ConfigurationWith((AvaloqGatewayKey, "https://avaloq.example.invalid"));

        using var provider = BuildProvider(configuration);
        var connectors = provider.GetServices<ICoreBankingConnector>().ToList();

        connectors.Should().ContainSingle();
        connectors[0].ConnectorId.Should().Be("AVALOQ_CBS");
    }

    [Fact]
    public void PreviouslyUnwiredConnectorsBecomeReachableWhenConfigured()
    {
        // TCS BaNCS ships a full implementation but was never registered, so the
        // registry reported a healthy estate while silently omitting it.
        var configuration = ConfigurationWith((TcsBancsGatewayKey, "https://bancs.example.invalid"));

        using var provider = BuildProvider(configuration);
        var connectors = provider.GetServices<ICoreBankingConnector>().ToList();

        connectors.Select(c => c.ConnectorId).Should().Contain("TCS_BANCS");
    }

    [Fact]
    public void OnlyConfiguredConnectorsAreRegistered()
    {
        var configuration = ConfigurationWith(
            (AvaloqGatewayKey, "https://avaloq.example.invalid"),
            (TcsBancsGatewayKey, "https://bancs.example.invalid"));

        using var provider = BuildProvider(configuration);
        var ids = provider.GetServices<ICoreBankingConnector>().Select(c => c.ConnectorId).ToList();

        ids.Should().BeEquivalentTo(new[] { "AVALOQ_CBS", "TCS_BANCS" });
    }

    [Fact]
    public void GetConfiguredConnectorSettings_ReportsOnlyConfiguredKeys()
    {
        var configuration = ConfigurationWith((AvaloqGatewayKey, "https://avaloq.example.invalid"));

        var configured = CoreBanking.Connectors.Module.DependencyInjection
            .GetConfiguredConnectorSettings(configuration);

        configured.Should().BeEquivalentTo(new[] { AvaloqGatewayKey });
    }

    [Fact]
    public void AllSixteenConnectorsAreEligibleForRegistration()
    {
        var everyGateway = new[]
        {
            "Avaloq", "Backbase", "Bantotal", "FIS", "Finacle", "Finastra", "Fiserv", "Flexcube",
            "Hogan", "Mambu", "Nucleus", "OFSS", "SAPBanking", "Silverlake", "TCSBaNCS", "Temenos",
        }.Select(name => ($"CoreBanking:{name}:GatewayUrl", $"https://{name}.example.invalid")).ToArray();

        using var provider = BuildProvider(ConfigurationWith(everyGateway));

        provider.GetServices<ICoreBankingConnector>().Should().HaveCount(16);
    }
}
