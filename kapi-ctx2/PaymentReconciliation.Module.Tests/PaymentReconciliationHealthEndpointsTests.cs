using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;
using PaymentReconciliation.Module.Services;

namespace PaymentReconciliation.Module.Tests;

public sealed class PaymentReconciliationHealthEndpointsTests
{
    [Fact]
    public async Task Liveness_returns_ok_when_backend_is_unavailable()
    {
        await using var application = await CreateApplicationAsync(false);

        using var response = await application.GetTestClient().GetAsync("/health/live");

        Assert.Equal(StatusCodes.Status200OK, (int)response.StatusCode);
        Assert.Contains("\"status\":\"live\"", await response.Content.ReadAsStringAsync());
    }

    [Theory]
    [InlineData("/health")]
    [InlineData("/health/ready")]
    public async Task Readiness_routes_fail_closed_when_backend_is_unavailable(string route)
    {
        await using var application = await CreateApplicationAsync(false);

        using var response = await application.GetTestClient().GetAsync(route);

        Assert.Equal(StatusCodes.Status503ServiceUnavailable, (int)response.StatusCode);
        Assert.Contains("\"status\":\"unavailable\"", await response.Content.ReadAsStringAsync());
    }

    [Theory]
    [InlineData("/health")]
    [InlineData("/health/ready")]
    public async Task Readiness_routes_return_ok_when_backend_is_ready(string route)
    {
        await using var application = await CreateApplicationAsync(true);

        using var response = await application.GetTestClient().GetAsync(route);

        Assert.Equal(StatusCodes.Status200OK, (int)response.StatusCode);
        Assert.Contains("\"status\":\"ready\"", await response.Content.ReadAsStringAsync());
    }

    private static async Task<WebApplication> CreateApplicationAsync(bool isReady)
    {
        var builder = WebApplication.CreateBuilder();
        builder.WebHost.UseTestServer();
        builder.Services.AddSingleton<IPaymentReconciliationBackendReadiness>(
            new StubBackendReadiness(isReady));

        var application = builder.Build();
        application.MapPaymentReconciliationHealth();
        await application.StartAsync();
        return application;
    }

    private sealed class StubBackendReadiness(bool isReady) : IPaymentReconciliationBackendReadiness
    {
        public Task<BackendReadinessResult> CheckAsync(CancellationToken cancellationToken = default)
            => Task.FromResult(new BackendReadinessResult(isReady, isReady ? "reachable" : "unavailable"));
    }
}