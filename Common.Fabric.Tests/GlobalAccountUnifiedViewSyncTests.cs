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
}