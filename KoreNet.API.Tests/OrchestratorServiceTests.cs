using System.Net;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using KoreNet.API.Services;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// The orchestrator previously swallowed transport/HTTP failures and returned a
/// fabricated success payload; these tests exist so a real failure is never masked.
/// </summary>
public sealed class OrchestratorServiceTests
{
    [Fact]
    public async Task ExecuteAsync_TransportFailure_ThrowsInsteadOfFabricatingSuccess()
    {
        var service = BuildService(_ => throw new HttpRequestException("connection refused"));

        await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.ExecuteAsync("settle", new Dictionary<string, object>()));
    }

    [Fact]
    public async Task ExecuteAsync_NonSuccessStatus_ThrowsWithUpstreamDetailPreserved()
    {
        var service = BuildService(_ => new HttpResponseMessage(HttpStatusCode.InternalServerError)
        {
            Content = new StringContent("orchestrator overloaded"),
        });

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.ExecuteAsync("settle", new Dictionary<string, object>()));
        Assert.IsType<HttpRequestException>(ex.InnerException);
        Assert.Contains("orchestrator overloaded", ex.InnerException!.Message);
    }

    [Fact]
    public async Task GetHealthAsync_TransportFailure_ThrowsInsteadOfReportingHealthy()
    {
        var service = BuildService(_ => throw new HttpRequestException("connection refused"));

        await Assert.ThrowsAsync<InvalidOperationException>(() => service.GetHealthAsync());
    }

    [Fact]
    public async Task ValidateAsync_MissingValidityField_ThrowsInsteadOfDefaultingToTrue()
    {
        var service = BuildService(_ => new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent("{}"),
        });

        await Assert.ThrowsAsync<InvalidOperationException>(() => service.ValidateAsync("id-1"));
    }

    private static OrchestratorService BuildService(
        Func<HttpRequestMessage, HttpResponseMessage> respond)
    {
        var config = new ConfigurationBuilder().Build();
        return new OrchestratorService(
            NullLogger<OrchestratorService>.Instance,
            new StubHttpClientFactory(new HttpClient(new RecordingHandler(respond))),
            config);
    }

    private sealed class StubHttpClientFactory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }

    private sealed class RecordingHandler(
        Func<HttpRequestMessage, HttpResponseMessage> respond) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) => Task.FromResult(respond(request));
    }
}
