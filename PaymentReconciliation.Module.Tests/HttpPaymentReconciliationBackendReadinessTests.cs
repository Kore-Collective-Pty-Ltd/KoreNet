using System.Net;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using PaymentReconciliation.Module.Services;

namespace PaymentReconciliation.Module.Tests;

public sealed class HttpPaymentReconciliationBackendReadinessTests
{
    [Fact]
    public async Task Missing_backend_url_is_not_ready()
    {
        var readiness = CreateReadiness(null, HttpStatusCode.OK);

        var result = await readiness.CheckAsync();

        Assert.False(result.IsReady);
        Assert.Contains("not configured", result.Reason);
    }

    [Fact]
    public async Task Non_success_backend_response_is_not_ready()
    {
        var readiness = CreateReadiness("https://backend.test/ready", HttpStatusCode.ServiceUnavailable);

        var result = await readiness.CheckAsync();

        Assert.False(result.IsReady);
        Assert.Contains("503", result.Reason);
    }

    [Fact]
    public async Task Successful_backend_response_is_ready()
    {
        var readiness = CreateReadiness("https://backend.test/ready", HttpStatusCode.OK);

        var result = await readiness.CheckAsync();

        Assert.True(result.IsReady);
    }

    private static HttpPaymentReconciliationBackendReadiness CreateReadiness(
        string? readinessUrl,
        HttpStatusCode statusCode)
    {
        var values = readinessUrl is null
            ? Array.Empty<KeyValuePair<string, string?>>()
            : [new KeyValuePair<string, string?>("PaymentReconciliation:BackendReadinessUrl", readinessUrl)];
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(values).Build();
        var httpClient = new HttpClient(new StubHttpMessageHandler(statusCode));

        return new HttpPaymentReconciliationBackendReadiness(
            httpClient,
            configuration,
            NullLogger<HttpPaymentReconciliationBackendReadiness>.Instance);
    }

    private sealed class StubHttpMessageHandler(HttpStatusCode statusCode) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
            => Task.FromResult(new HttpResponseMessage(statusCode));
    }
}