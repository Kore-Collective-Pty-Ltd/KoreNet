using System.Text.Json;
using HealthChecks.UI.Client;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class HealthResponseWriterTests
{
    [Theory]
    [InlineData("/api/health", 200, "Healthy")]
    [InlineData("/api/Health", 200, "Healthy")]
    [InlineData("/api/health/", 200, "Healthy")]
    [InlineData("/health", 503, "Unhealthy")]
    [InlineData("/health/ready", 503, "Unhealthy")]
    public async Task HealthRoutesSelectExplicitProbesAndPreserveDependencyFailures(string route, int expectedStatus, string expectedHealth)
    {
        var builder = WebApplication.CreateBuilder();
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Services.AddHealthChecks().AddCheck("dependency",
            () => HealthCheckResult.Unhealthy("Synthetic dependency failure"), tags: new[] { "ready" });
        builder.Services.AddControllers()
            .AddApplicationPart(typeof(KoreNet.API.Controllers.HealthController).Assembly)
            .ConfigureApplicationPartManager(manager => manager.FeatureProviders.Add(new HealthControllerOnly()));
        await using var app = builder.Build();
        app.UseRouting();
        app.Use(async (context, next) =>
        {
            var action = context.GetEndpoint()?.Metadata
                .GetMetadata<Microsoft.AspNetCore.Mvc.Controllers.ControllerActionDescriptor>();
            context.Response.Headers["X-Test-Controller"] = action?.ControllerName ?? "none";
            if (action is not null)
            {
                context.Response.StatusCode = 409;
                return;
            }
            await next();
        });
        app.MapControllers();
        app.MapHealthChecks("/api/health", new HealthCheckOptions
        {
            Predicate = _ => false,
            ResponseWriter = UIResponseWriter.WriteHealthCheckUIResponse,
        }).AllowAnonymous();
        app.MapHealthChecks("/health", new HealthCheckOptions
        {
            ResponseWriter = UIResponseWriter.WriteHealthCheckUIResponse,
        }).AllowAnonymous();
        app.MapHealthChecks("/health/ready", new HealthCheckOptions
        {
            Predicate = check => check.Tags.Contains("ready"),
            ResponseWriter = UIResponseWriter.WriteHealthCheckUIResponse,
        }).AllowAnonymous();
        await app.StartAsync();
        try
        {
            using var handler = new HttpClientHandler { UseProxy = false, AllowAutoRedirect = false };
            using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(5) };
            using var response = await client.GetAsync(app.Urls.Single() + route);
            Assert.Equal("none", Assert.Single(response.Headers.GetValues("X-Test-Controller")));
            Assert.Equal(expectedStatus, (int)response.StatusCode);
            using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
            Assert.Equal(expectedHealth, document.RootElement.GetProperty("status").GetString());
        }
        finally
        {
            await app.StopAsync();
        }
    }

    private sealed class HealthControllerOnly : Microsoft.AspNetCore.Mvc.ApplicationParts.IApplicationFeatureProvider<Microsoft.AspNetCore.Mvc.Controllers.ControllerFeature>
    {
        public void PopulateFeature(IEnumerable<Microsoft.AspNetCore.Mvc.ApplicationParts.ApplicationPart> parts,
            Microsoft.AspNetCore.Mvc.Controllers.ControllerFeature feature)
        {
            var target = typeof(KoreNet.API.Controllers.HealthController);
            foreach (var controller in feature.Controllers.Where(controller => controller.AsType() != target).ToArray())
                feature.Controllers.Remove(controller);
        }
    }

    [Fact]
    public async Task JsonHealthEndpointReturnsHeadersOverRealHttp()
    {
        var builder = WebApplication.CreateBuilder();
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Services.AddHealthChecks();
        await using var app = builder.Build();
        app.MapHealthChecks("/api/health", new HealthCheckOptions
        {
            Predicate = _ => false,
            ResponseWriter = UIResponseWriter.WriteHealthCheckUIResponse,
        });
        await app.StartAsync();
        try
        {
            using var handler = new HttpClientHandler { UseProxy = false, AllowAutoRedirect = false };
            using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(5) };
            using var response = await client.GetAsync(app.Urls.Single() + "/api/health", HttpCompletionOption.ResponseHeadersRead);
            response.EnsureSuccessStatusCode();
            using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
            Assert.Equal("Healthy", document.RootElement.GetProperty("status").GetString());
        }
        finally
        {
            await app.StopAsync();
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task JsonWriterCompletesForEmptyAndDependencyReports(bool empty)
    {
        var entries = new Dictionary<string, HealthReportEntry>();
        if (!empty)
        {
            entries.Add("dependency", new HealthReportEntry(HealthStatus.Unhealthy,
                "Test dependency unavailable", TimeSpan.FromMilliseconds(2), null,
                new Dictionary<string, object>()));
        }
        var report = new HealthReport(entries, TimeSpan.FromMilliseconds(3));
        var context = new DefaultHttpContext();
        using var body = new MemoryStream();
        context.Response.Body = body;
        context.Response.StatusCode = empty ? 200 : 503;

        await UIResponseWriter.WriteHealthCheckUIResponse(context, report).WaitAsync(TimeSpan.FromSeconds(2));

        body.Position = 0;
        using var document = await JsonDocument.ParseAsync(body);
        Assert.Equal(empty ? "Healthy" : "Unhealthy", document.RootElement.GetProperty("status").GetString());
        Assert.Equal(empty ? 200 : 503, context.Response.StatusCode);
    }
}