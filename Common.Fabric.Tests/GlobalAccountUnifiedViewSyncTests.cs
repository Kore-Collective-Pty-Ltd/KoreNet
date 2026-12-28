using System.Net;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests;

public class GlobalAccountUnifiedViewSyncTests
{
    private sealed class Handler(Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> handle) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
            => handle(request, cancellationToken);
    }

    private static GlobalAccountUnifiedViewOrchestrator Create(HttpClient client, bool overrideEnabled = false)
    {
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(value => value.CreateClient(It.IsAny<string>())).Returns(client);
        var audit = new Mock<IAuditTrail>();
        audit.Setup(value => value.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["SovereignStackOverride:Enabled"] = overrideEnabled.ToString()
        }).Build();
        return new GlobalAccountUnifiedViewOrchestrator(NullLogger<GlobalAccountUnifiedViewOrchestrator>.Instance,
            factory.Object, Mock.Of<ILickSigner>(), audit.Object, configuration: configuration);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task UnavailableServicesNeverBecomeSuccessfulUnderOverride(bool overrideEnabled)
    {
        using var client = new HttpClient(new Handler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.ServiceUnavailable))))
            { BaseAddress = new Uri("https://test.invalid") };
        var result = await Create(client, overrideEnabled).SyncUnifiedViewAsync("test-account");
        Assert.False(result.Success);
        Assert.Equal(0, result.ServicesSynced);
        Assert.Empty(result.SyncedServices);
    }

    [Fact]
    public async Task PartialAcceptanceReportsOnlyActualSuccessfulTargets()
    {
        using var client = new HttpClient(new Handler((request, _) => Task.FromResult(new HttpResponseMessage(
            request.RequestUri!.AbsolutePath.Contains("korenet-treasury/") ? HttpStatusCode.OK : HttpStatusCode.BadGateway))))
            { BaseAddress = new Uri("https://test.invalid") };
        var result = await Create(client).SyncUnifiedViewAsync("test-account");
        Assert.False(result.Success);
        Assert.Equal(1, result.ServicesSynced);
        Assert.Equal("korenet-treasury", Assert.Single(result.SyncedServices));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task UnavailableReadSourcesNeverBecomeSuccessfulUnderOverride(bool overrideEnabled)
    {
        using var client = new HttpClient(new Handler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.ServiceUnavailable))))
            { BaseAddress = new Uri("https://test.invalid") };
        var service = Create(client, overrideEnabled);
        Assert.False((await service.GetUnifiedAccountViewAsync("test-account")).Success);
        Assert.False((await service.AggregateAccountPositionsAsync("test-entity")).Success);
        Assert.False((await service.GetGlobalEntitySummaryAsync("test-entity")).Success);
    }

    [Theory]
    [InlineData(HttpStatusCode.UnprocessableEntity)]
    [InlineData(HttpStatusCode.ServiceUnavailable)]
    public async Task UnverifiedTransactionNeverBecomesPostedUnderOverride(HttpStatusCode status)
    {
        using var client = new HttpClient(new Handler((_, _) => Task.FromResult(new HttpResponseMessage(status))))
            { BaseAddress = new Uri("https://test.invalid") };
        var result = await Create(client, true).QueryTransactionStoreAsync("b046d265-a69e-45c6-aeb2-e74106969b0d");
        Assert.False(result.Found);
        Assert.Equal("ERROR", result.CoreStatus);
        Assert.Equal("ERROR", result.KoreStatus);
    }

    [Fact]
    public async Task TransportFailureNeverBecomesSuccessfulUnderOverride()
    {
        using var client = new HttpClient(new Handler((_, _) => throw new HttpRequestException("test transport failure")))
            { BaseAddress = new Uri("https://test.invalid") };
        Assert.False((await Create(client, true).GetUnifiedAccountViewAsync("test-account")).Success);
    }

    [Fact]
    public async Task AllAcceptedRequestsAreAccountScopedAndCorrelated()
    {
        var correlations = new System.Collections.Concurrent.ConcurrentBag<string>();
        using var client = new HttpClient(new Handler(async (request, cancellationToken) =>
        {
            correlations.Add(Assert.Single(request.Headers.GetValues("X-Correlation-ID")));
            Assert.Equal("{\"accountId\":\"test-account\"}", await request.Content!.ReadAsStringAsync(cancellationToken));
            return new HttpResponseMessage(HttpStatusCode.OK);
        })) { BaseAddress = new Uri("https://test.invalid") };
        var result = await Create(client).SyncUnifiedViewAsync("test-account");
        Assert.True(result.Success);
        Assert.Equal(5, result.ServicesSynced);
        Assert.Single(correlations.Distinct());
    }

    [Fact]
    public async Task CancellationPropagates()
    {
        using var client = new HttpClient(new Handler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK))))
            { BaseAddress = new Uri("https://test.invalid") };
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Create(client).SyncUnifiedViewAsync("test-account", cancellation.Token));
    }

    [Theory]
    [InlineData("{}")]
    [InlineData("null")]
    [InlineData("{\"entityId\":\"entity\",\"linkedAccounts\":[]}")]
    public async Task IncompleteReadResponseIsNotAZeroBalance(string body)
    {
        using var client = new HttpClient(new Handler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            { Content = new StringContent(body) }))) { BaseAddress = new Uri("https://test.invalid") };
        Assert.False((await Create(client).GetUnifiedAccountViewAsync("test-account")).Success);
    }

    [Fact]
    public async Task MixedCurrencyPositionsAreNotSummed()
    {
        using var client = new HttpClient(new Handler((_, _) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            { Content = new StringContent("{\"positions\":{\"USD\":10,\"ZAR\":20}}") }))) { BaseAddress = new Uri("https://test.invalid") };
        var result = await Create(client).AggregateAccountPositionsAsync("test-entity");
        Assert.False(result.Success);
        Assert.Equal(2, result.PositionsByCurrency.Count);
    }

    [Theory]
    [InlineData(HttpStatusCode.ServiceUnavailable, "[]")]
    [InlineData(HttpStatusCode.OK, "[]")]
    [InlineData(HttpStatusCode.OK, "null")]
    public async Task FailedOrEmptyDiscoveryCannotReportOrchestrationSuccess(HttpStatusCode status, string body)
    {
        using var client = new HttpClient(new Handler((_, _) => Task.FromResult(new HttpResponseMessage(status)
            { Content = new StringContent(body) }))) { BaseAddress = new Uri("https://test.invalid") };
        var result = await Create(client).ExecuteFullUnifiedViewOrchestrationAsync();
        Assert.False(result.Success);
        Assert.Equal(0, result.TotalAccountsSynced);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task OrchestrationCountsOnlyCompletedAccountSyncs(bool rejectSync)
    {
        var posts = 0;
        using var client = new HttpClient(new Handler((request, _) =>
        {
            if (request.Method == HttpMethod.Post)
            {
                Interlocked.Increment(ref posts);
                return Task.FromResult(new HttpResponseMessage(rejectSync ? HttpStatusCode.BadGateway : HttpStatusCode.OK));
            }
            var body = request.RequestUri!.AbsolutePath == "/api/accounts/entities"
                ? "[\"test-account\",\"test-account\"]"
                : "{\"entityId\":\"test-entity\",\"totalBalance\":0,\"currency\":\"ZAR\",\"linkedAccounts\":[\"test-account\"]}";
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent(body) });
        })) { BaseAddress = new Uri("https://test.invalid") };
        var result = await Create(client).ExecuteFullUnifiedViewOrchestrationAsync();
        Assert.Equal(!rejectSync, result.Success);
        Assert.Equal(rejectSync ? 0 : 1, result.TotalAccountsSynced);
        Assert.Equal(rejectSync ? 1 : 0, result.FailedEntities);
        Assert.Equal(5, posts);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task ProvisioningRequiresAllTargetsAndSharesCorrelation(bool rejectOne)
    {
        var correlations = new System.Collections.Concurrent.ConcurrentBag<string>();
        var provisionIds = new System.Collections.Concurrent.ConcurrentBag<string>();
        using var client = new HttpClient(new Handler(async (request, cancellationToken) =>
        {
            correlations.Add(Assert.Single(request.Headers.GetValues("X-Correlation-ID")));
            using var payload = System.Text.Json.JsonDocument.Parse(await request.Content!.ReadAsStringAsync(cancellationToken));
            Assert.Equal("test-account", payload.RootElement.GetProperty("accountId").GetString());
            provisionIds.Add(payload.RootElement.GetProperty("provisionId").GetString()!);
            return new HttpResponseMessage(rejectOne && request.RequestUri!.Host.StartsWith("korenet-treasury.")
                ? HttpStatusCode.ServiceUnavailable : HttpStatusCode.OK);
        }));
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(value => value.CreateClient(It.IsAny<string>())).Returns(client);
        var audit = new Mock<IAuditTrail>();
        audit.Setup(value => value.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        var service = new GlobalAccountOrchestrator(NullLogger<GlobalAccountOrchestrator>.Instance,
            factory.Object, Mock.Of<ILickSigner>(), audit.Object);
        var result = await service.ProvisionGlobalAccountAsync("test-account", "test-institution", "ZAR");
        Assert.Equal(!rejectOne, result.Provisioned);
        Assert.Equal(7, correlations.Count);
        Assert.Single(correlations.Distinct());
        Assert.Equal(result.ProvisionId, Assert.Single(provisionIds.Distinct()));
        audit.Verify(value => value.LogAsync("AccountProvisioningCompleted", It.IsAny<object>()), Times.Once);
    }
}
