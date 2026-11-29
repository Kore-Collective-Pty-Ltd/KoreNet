using System.Reflection;
using System.Text.Json;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptHealthRuntimeTests
{
    private static System.Security.Claims.ClaimsPrincipal AuthenticatedTenant() =>
        new(new System.Security.Claims.ClaimsIdentity(
            [new System.Security.Claims.Claim("tenant", "health-runtime-tenant")], "health-runtime-fixture"));

    private sealed class Publisher : IEventPublisher
    {
        public bool Fail { get; set; }
        public List<(string Topic, object Payload)> Events { get; } = [];
        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            if (Fail) throw new IOException("Private transport failure");
            Events.Add((topic, payload));
            return Task.CompletedTask;
        }
        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(!Fail);
    }

    public class TeamsProxy : DispatchProxy
    {
        public List<TeamsAlert> Alerts { get; } = [];
        public bool Delivered { get; set; } = true;
        protected override object? Invoke(MethodInfo? targetMethod, object?[]? args)
        {
            if (targetMethod?.Name != nameof(ITeamsNotificationService.SendAlertAsync))
                throw new InvalidOperationException("Unexpected Teams operation");
            Alerts.Add((TeamsAlert)args![0]!);
            return Task.FromResult(Delivered);
        }
    }

    private static IConfiguration Config(string? channel = "ops") => new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string, string?> { ["Krpt:HealthCheck:TeamsChannelId"] = channel }).Build();

    private static KrptHealthCheckAudit Audit(string eventType = "krpt.healthcheck.failed") =>
        new(eventType, "correlation", "cause", DateTimeOffset.UtcNow, KrptSystemHealthCheckHandler.Id, "Unhealthy");

    [Fact]
    public async Task Failure_routes_to_infrastructure_topic_and_Teams_with_correlation()
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
        await new KrptHealthCheckAuditSink(publisher, teams, Config()).PublishAsync(Audit(), default);
        var publication = Assert.Single(publisher.Events);
        Assert.Equal("korenet-infrastructure-errors", publication.Topic);
        using var payload = JsonDocument.Parse(JsonSerializer.Serialize(publication.Payload));
        Assert.Equal("correlation", payload.RootElement.GetProperty("correlationId").GetString());
        Assert.Equal("HIGH", payload.RootElement.GetProperty("severity").GetString());
        Assert.Equal("correlation", Assert.Single(((TeamsProxy)(object)teams).Alerts).AdditionalInfo!["correlationId"]);
    }

    [Fact]
    public async Task Bus_failure_still_alerts_Teams_and_throws_without_private_details()
    {
        var teams = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
        var sink = new KrptHealthCheckAuditSink(new Publisher { Fail = true }, teams, Config());
        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() => sink.PublishAsync(Audit("krpt.healthcheck.started"), default));
        Assert.DoesNotContain("Private", failure.ToString());
        Assert.Equal("AUDIT_PUBLICATION_FAILED", Assert.Single(((TeamsProxy)(object)teams).Alerts).Description);
    }

    [Fact]
    public async Task Missing_channel_or_failed_alert_never_returns_success()
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
        await Assert.ThrowsAsync<InvalidOperationException>(() => new KrptHealthCheckAuditSink(publisher, teams, Config(null)).PublishAsync(Audit(), default));
        Assert.Empty(publisher.Events);
        ((TeamsProxy)(object)teams).Delivered = false;
        await Assert.ThrowsAsync<InvalidOperationException>(() => new KrptHealthCheckAuditSink(publisher, teams, Config()).PublishAsync(Audit(), default));
    }

    [Fact]
    public async Task Configured_sink_failed_Teams_publication_prevents_runtime_success()
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
        var proxy = (TeamsProxy)(object)teams;
        proxy.Delivered = false;
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var checks = 0;
        services.AddHealthChecks().AddCheck("local-probe", () =>
        {
            checks++;
            return Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Unhealthy();
        });
        services.AddSingleton<IKrptHealthCheckAuditSink>(new KrptHealthCheckAuditSink(publisher, teams, Config()));
        using var provider = services.BuildServiceProvider();
        var controller = new KrptHealthController(KrptConformanceTests.LoadRegistry(), provider.GetRequiredService<KrptSystemHealthCheckHandler>(),
            provider.GetRequiredService<KrptSystemReadinessHandler>(), provider.GetRequiredService<KrptSystemLivenessHandler>())
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext { TraceIdentifier = "teams-failure-trace", User = AuthenticatedTenant() } },
        };
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() => controller.Check(deadline.Token).WaitAsync(deadline.Token));

        Assert.Equal("System health-check audit publication failed.", failure.Message);
        Assert.Null(failure.InnerException);
        Assert.Equal(1, checks);
        Assert.Equal(new[] { "sentinel-events", "korenet-infrastructure-errors" }, publisher.Events.Select(publication => publication.Topic));
        var alert = Assert.Single(proxy.Alerts);
        Assert.Equal("Unhealthy", alert.Description);
        Assert.Equal("teams-failure-trace", alert.AdditionalInfo!["correlationId"]);
    }

    [Fact]
    public async Task Runtime_endpoint_runs_a_configured_check_and_has_ZeroTrust_policy()
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var checks = 0;
        services.AddHealthChecks().AddCheck("local-probe", () =>
        {
            checks++;
            return Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Healthy();
        });
        services.AddTransient<KrptSystemHealthCheckHandler>();
        services.AddSingleton<IKrptHealthCheckAuditSink>(new KrptHealthCheckAuditSink(publisher, teams, Config()));
        using var provider = services.BuildServiceProvider();
        var controller = new KrptHealthController(KrptConformanceTests.LoadRegistry(), provider.GetRequiredService<KrptSystemHealthCheckHandler>(),
            provider.GetRequiredService<KrptSystemReadinessHandler>(), provider.GetRequiredService<KrptSystemLivenessHandler>())
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext { TraceIdentifier = "request-trace", User = AuthenticatedTenant() } },
        };
        var response = await controller.Check(default);
        var result = Assert.IsType<KrptDispatchResult>(Assert.IsType<OkObjectResult>(response.Result).Value);
        Assert.True(result.Executed);
        Assert.Equal("request-trace", result.CorrelationId);
        Assert.Equal(1, checks);
        Assert.All(publisher.Events, audit => Assert.Equal("sentinel-events", audit.Topic));
        Assert.Empty(((TeamsProxy)(object)teams).Alerts);
        Assert.Equal("ZeroTrust", typeof(KrptHealthController).GetCustomAttribute<AuthorizeAttribute>()!.Policy);
        Assert.Null(typeof(KrptHealthController).GetCustomAttribute<AllowAnonymousAttribute>());
        Assert.NotNull(typeof(KrptHealthController).GetMethod("Check")!.GetCustomAttribute<HttpPostAttribute>());
    }

    [Theory]
    [InlineData(Microsoft.Extensions.Diagnostics.HealthChecks.HealthStatus.Healthy, false, true)]
    [InlineData(Microsoft.Extensions.Diagnostics.HealthChecks.HealthStatus.Degraded, true, true)]
    [InlineData(Microsoft.Extensions.Diagnostics.HealthChecks.HealthStatus.Unhealthy, true, true)]
    [InlineData(Microsoft.Extensions.Diagnostics.HealthChecks.HealthStatus.Degraded, true, false)]
    public async Task Degraded_endpoint_uses_configured_checks_and_requires_alert_delivery(
        Microsoft.Extensions.Diagnostics.HealthChecks.HealthStatus status, bool supported, bool delivered)
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
        var proxy = (TeamsProxy)(object)teams;
        proxy.Delivered = delivered;
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddHealthChecks().AddCheck("local-probe", () => new Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult(status));
        services.AddSingleton<IKrptHealthCheckAuditSink>(new KrptHealthCheckAuditSink(publisher, teams, Config()));
        using var provider = services.BuildServiceProvider();
        var controller = new KrptHealthController(KrptConformanceTests.LoadRegistry(), provider.GetRequiredService<KrptSystemHealthCheckHandler>(),
            provider.GetRequiredService<KrptSystemReadinessHandler>(), provider.GetRequiredService<KrptSystemLivenessHandler>())
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext { TraceIdentifier = "degraded-trace", User = AuthenticatedTenant() } },
        };
        var handler = provider.GetRequiredService<KrptSystemDegradedHandler>();
        if (!delivered)
            await Assert.ThrowsAsync<InvalidOperationException>(() => controller.Degraded(handler, default));
        else
        {
            var response = await controller.Degraded(handler, default);
            var result = Assert.IsType<KrptDispatchResult>(Assert.IsType<OkObjectResult>(response.Result).Value);
            Assert.Equal(supported, result.Executed);
            Assert.Equal(KrptSystemDegradedHandler.Id, result.TriggerId);
            Assert.Equal("degraded-trace", result.CorrelationId);
        }
        Assert.Equal(supported ? "korenet-infrastructure-errors" : "sentinel-events", publisher.Events[^1].Topic);
        Assert.Equal(supported ? 1 : 0, proxy.Alerts.Count);
        var method = typeof(KrptHealthController).GetMethod(nameof(KrptHealthController.Degraded))!;
        Assert.Null(method.GetCustomAttribute<AllowAnonymousAttribute>());
        Assert.Equal("/api/krpt/system/degraded", method.GetCustomAttribute<HttpPostAttribute>()!.Template);
        Assert.Equal("ZeroTrust", typeof(KrptHealthController).GetCustomAttribute<AuthorizeAttribute>()!.Policy);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Specialized_endpoints_dispatch_fixed_ids_and_preserve_audit_routing(bool readiness)
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddHealthChecks().AddCheck("ready-probe", () => Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Unhealthy(), tags: ["ready"]);
        services.AddSingleton<IKrptHealthCheckAuditSink>(new KrptHealthCheckAuditSink(publisher, teams, Config()));
        using var provider = services.BuildServiceProvider();
        var controller = new KrptHealthController(KrptConformanceTests.LoadRegistry(), provider.GetRequiredService<KrptSystemHealthCheckHandler>(),
            provider.GetRequiredService<KrptSystemReadinessHandler>(), provider.GetRequiredService<KrptSystemLivenessHandler>())
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext { TraceIdentifier = "scoped-trace", User = AuthenticatedTenant() } },
        };
        var response = readiness ? await controller.Readiness(default) : await controller.Liveness(default);
        var result = Assert.IsType<KrptDispatchResult>(Assert.IsType<OkObjectResult>(response.Result).Value);
        Assert.Equal(readiness ? KrptSystemReadinessHandler.Id : KrptSystemLivenessHandler.Id, result.TriggerId);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(readiness ? "Unhealthy" : "Healthy", detail.RootElement.GetProperty("status").GetString());
        Assert.Equal(readiness ? "host-readiness" : "host-process-only", detail.RootElement.GetProperty("scope").GetString());
        Assert.Equal(readiness ? "korenet-infrastructure-errors" : "sentinel-events", publisher.Events[^1].Topic);
        Assert.Equal(readiness ? 1 : 0, ((TeamsProxy)(object)teams).Alerts.Count);
        var method = typeof(KrptHealthController).GetMethod(readiness ? "Readiness" : "Liveness")!;
        Assert.Null(method.GetCustomAttribute<AllowAnonymousAttribute>());
        Assert.Equal(readiness ? "/api/krpt/system/readiness" : "/api/krpt/system/liveness", method.GetCustomAttribute<HttpPostAttribute>()!.Template);
    }
}