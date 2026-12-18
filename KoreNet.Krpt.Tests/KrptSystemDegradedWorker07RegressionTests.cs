using System.Collections.Concurrent;
using System.Reflection;
using System.Security.Claims;
using System.Text.Json;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemDegradedWorker07RegressionTests
{
    private sealed class Publisher : IEventPublisher
    {
        public List<(string Topic, JsonElement Payload)> Events { get; } = [];
        public bool Fail { get; init; }

        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            if (Fail) throw new IOException("private-transport-failure");
            Events.Add((topic, JsonSerializer.SerializeToElement(payload)));
            return Task.CompletedTask;
        }

        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(!Fail);
    }

    private sealed class AuditSink : IKrptHealthCheckAuditSink
    {
        public ConcurrentQueue<KrptHealthCheckAudit> Events { get; } = new();

        public Task PublishAsync(KrptHealthCheckAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Enqueue(audit);
            return Task.CompletedTask;
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Cancellation_never_returns_observed_degradation(bool cancelledBeforeDispatch)
    {
        using var cancellation = new CancellationTokenSource();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var calls = 0;
        services.AddHealthChecks().AddCheck("worker07-cancellation-probe", () =>
        {
            Interlocked.Increment(ref calls);
            cancellation.Cancel();
            return HealthCheckResult.Degraded();
        });
        var sink = new AuditSink();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        using var provider = services.BuildServiceProvider();
        var registry = KrptConformanceTests.LoadRegistry();
        var envelope = KrptConformanceTests.EnvelopeFor(
            registry.Get(KrptSystemDegradedHandler.Id), KrptExecutionMode.Validate);
        if (cancelledBeforeDispatch) cancellation.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptDispatcher(registry, provider.GetServices<IKrptTriggerHandler>())
                .DispatchAsync(envelope, ct: cancellation.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.Equal(cancelledBeforeDispatch ? 0 : 1, calls);
        Assert.DoesNotContain(sink.Events, audit => audit.Status is "Degraded" or "Unhealthy");
        if (cancelledBeforeDispatch)
            Assert.Empty(sink.Events);
        else
            Assert.Equal("CANCELLED", sink.Events.Last().Status);
    }

    [Theory]
    [InlineData("kind")]
    [InlineData("risk")]
    [InlineData("authorization")]
    [InlineData("version")]
    [InlineData("audit")]
    [InlineData("classification")]
    [InlineData("domain")]
    [InlineData("correlation")]
    [InlineData("event")]
    public async Task Invalid_envelope_metadata_is_rejected_before_host_probe(string field)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var calls = 0;
        services.AddHealthChecks().AddCheck("worker07-metadata-probe", () =>
        {
            Interlocked.Increment(ref calls);
            return HealthCheckResult.Degraded();
        });
        var sink = new AuditSink();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        using var provider = services.BuildServiceProvider();
        var registry = KrptConformanceTests.LoadRegistry();
        var envelope = KrptConformanceTests.EnvelopeFor(
            registry.Get(KrptSystemDegradedHandler.Id), KrptExecutionMode.Validate);
        envelope = field switch
        {
            "kind" => envelope with { Kind = KrptKind.Event },
            "risk" => envelope with { Risk = KrptRisk.Low },
            "authorization" => envelope with { Authorization = KrptAuthorization.Operator },
            "version" => envelope with { Version = "2.0.0" },
            "audit" => envelope with { AuditClassification = "SECURITY" },
            "classification" => envelope with { DataClassification = "RESTRICTED" },
            "domain" => envelope with { Domain = "SECURITY" },
            "correlation" => envelope with { CorrelationId = " " },
            "event" => envelope with { KrptId = " " },
            _ => throw new ArgumentOutOfRangeException(nameof(field)),
        };

        await Assert.ThrowsAsync<ArgumentException>(() =>
            provider.GetRequiredService<KrptSystemDegradedHandler>().HandleAsync(envelope));

        Assert.Equal(0, calls);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task Existing_controller_dispatches_degraded_observation_to_bus_and_Teams()
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        using var provider = Runtime(publisher, teams);
        var controller = Controller(provider, ["worker07-tenant"]);

        var response = await controller.Degraded(provider.GetRequiredService<KrptSystemDegradedHandler>(), default);

        var result = Assert.IsType<KrptDispatchResult>(Assert.IsType<OkObjectResult>(response.Result).Value);
        Assert.True(result.Executed);
        Assert.Equal(KrptSystemDegradedHandler.Id, result.TriggerId);
        Assert.Equal("worker07-request", result.CorrelationId);
        Assert.Equal(new[] { "sentinel-events", "korenet-infrastructure-errors" },
            publisher.Events.Select(publication => publication.Topic));
        Assert.All(publisher.Events, publication =>
        {
            Assert.Equal("worker07-request", publication.Payload.GetProperty("correlationId").GetString());
            Assert.Equal("worker07-request", publication.Payload.GetProperty("causationId").GetString());
            Assert.Equal(KrptSystemDegradedHandler.Id, publication.Payload.GetProperty("triggerId").GetString());
            Assert.DoesNotContain("private-", publication.Payload.GetRawText());
        });
        Assert.Equal("Degraded", publisher.Events.Last().Payload.GetProperty("status").GetString());
        Assert.Equal("HIGH", publisher.Events.Last().Payload.GetProperty("severity").GetString());
        var alert = Assert.Single(((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Alerts);
        Assert.Equal("worker07-request", alert.AdditionalInfo!["correlationId"]);
        Assert.Equal("ZeroTrust", typeof(KrptHealthController).GetCustomAttribute<AuthorizeAttribute>()!.Policy);
        var method = typeof(KrptHealthController).GetMethod(nameof(KrptHealthController.Degraded))!;
        Assert.Equal("/api/krpt/system/degraded", method.GetCustomAttribute<HttpPostAttribute>()!.Template);
        Assert.Null(typeof(KrptHealthController).GetCustomAttribute<AllowAnonymousAttribute>());
        Assert.Null(method.GetCustomAttribute<AllowAnonymousAttribute>());
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(false, false)]
    public async Task Producer_does_not_return_success_when_bus_or_Teams_delivery_fails(bool busFails, bool teamsDelivered)
    {
        var publisher = new Publisher { Fail = busFails };
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        ((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Delivered = teamsDelivered;
        using var provider = Runtime(publisher, teams);
        var controller = Controller(provider, ["worker07-tenant"]);

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            controller.Degraded(provider.GetRequiredService<KrptSystemDegradedHandler>(), default));

        Assert.DoesNotContain("private-", error.ToString());
        Assert.Single(((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Alerts);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    public async Task Unsupported_dispatch_modes_never_publish_observed_degradation(KrptExecutionMode mode)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var calls = 0;
        services.AddHealthChecks().AddCheck("local", () =>
        {
            Interlocked.Increment(ref calls);
            return HealthCheckResult.Degraded();
        });
        var sink = new AuditSink();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        using var provider = services.BuildServiceProvider();
        var registry = KrptConformanceTests.LoadRegistry();
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(KrptSystemDegradedHandler.Id), mode);

        var result = await new KrptDispatcher(registry, provider.GetServices<IKrptTriggerHandler>()).DispatchAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(0, calls);
        Assert.DoesNotContain(sink.Events, audit => audit.Status == "Degraded");
    }

    [Fact]
    public async Task Empty_host_probe_set_cannot_substantiate_degradation()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var sink = new AuditSink();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        using var provider = services.BuildServiceProvider();
        var registry = KrptConformanceTests.LoadRegistry();
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(KrptSystemDegradedHandler.Id), KrptExecutionMode.Validate);

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptDispatcher(registry, provider.GetServices<IKrptTriggerHandler>()).DispatchAsync(envelope));

        Assert.Equal("CHECK_FAILED", sink.Events.Last().Status);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    [Trait("CoordinatorRepair", "TenantBinding")]
    public async Task Authenticated_producer_must_reject_missing_or_ambiguous_tenant_before_probe(bool ambiguous)
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        using var provider = Runtime(publisher, teams);
        var controller = Controller(provider, ambiguous ? ["tenant-one", "tenant-two"] : []);

        var response = await controller.Degraded(provider.GetRequiredService<KrptSystemDegradedHandler>(), default);

        Assert.IsType<ForbidResult>(response.Result);
        Assert.DoesNotContain(publisher.Events, publication =>
            publication.Payload.GetProperty("status").GetString() == "Degraded");
    }

    [Fact]
    [Trait("CoordinatorRepair", "CatalogModeDrift")]
    public async Task Producer_must_refuse_changed_catalog_mode_instead_of_forcing_Validate()
    {
        var registry = KrptTriggerRegistry.Load("""
            {"schemaVersion":"1.0.0","domains":[{"id":"SYSTEM","defaults":{
              "kind":"ALERT","risk":"MEDIUM","authorization":"SERVICE","mode":"LIVE_EXECUTION",
              "auditClassification":"OPERATIONAL","dataClassification":"INTERNAL"},
              "triggers":[{"id":"KRPT.SYSTEM.DEGRADED"}]}]}
            """);
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        using var provider = Runtime(publisher, teams);
        var controller = Controller(provider, ["worker07-tenant"], registry);

        var response = await controller.Degraded(provider.GetRequiredService<KrptSystemDegradedHandler>(), default);

        var problem = Assert.IsType<ObjectResult>(response.Result);
        Assert.Equal(503, problem.StatusCode);
        Assert.Empty(publisher.Events);
    }

    private static ServiceProvider Runtime(Publisher publisher, ITeamsNotificationService teams)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddHealthChecks().AddCheck("worker07-local-probe", () =>
            HealthCheckResult.Degraded("private-description"));
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["Krpt:HealthCheck:TeamsChannelId"] = "worker07-isolated-channel" }).Build();
        services.AddSingleton<IKrptHealthCheckAuditSink>(new KrptHealthCheckAuditSink(publisher, teams, configuration));
        return services.BuildServiceProvider();
    }

    private static KrptHealthController Controller(ServiceProvider provider, string[] tenants,
        KrptTriggerRegistry? registry = null)
    {
        var claims = new List<Claim> { new("roles", "worker07-test-role"), new("client_cert_auth", "true") };
        claims.AddRange(tenants.Select(tenant => new Claim("tenant", tenant)));
        return new KrptHealthController(registry ?? KrptConformanceTests.LoadRegistry(),
            provider.GetRequiredService<KrptSystemHealthCheckHandler>(),
            provider.GetRequiredService<KrptSystemReadinessHandler>(),
            provider.GetRequiredService<KrptSystemLivenessHandler>())
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    TraceIdentifier = "worker07-request",
                    User = new ClaimsPrincipal(new ClaimsIdentity(claims, "worker07-isolated-test")),
                },
            },
        };
    }

    [Theory]
    [InlineData(HealthStatus.Degraded, true)]
    [InlineData(HealthStatus.Unhealthy, true)]
    [InlineData(HealthStatus.Healthy, false)]
    public async Task Registered_degraded_handler_uses_host_evidence_and_redacts_dependency_details(
        HealthStatus status, bool observed)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddKrptSystemHealthCheck();
        var calls = 0;
        services.AddHealthChecks().AddCheck("zulu-dependency", () =>
        {
            Interlocked.Increment(ref calls);
            return new HealthCheckResult(status, "private-description", new Exception("private-exception"),
                new Dictionary<string, object> { ["private-key"] = "private-value" });
        });
        services.AddHealthChecks().AddCheck("alpha-dependency", () => HealthCheckResult.Healthy());
        var sink = new AuditSink();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        using var provider = services.BuildServiceProvider();
        var registry = KrptConformanceTests.LoadRegistry();
        var specification = registry.Get(KrptSystemDegradedHandler.Id);
        Assert.Equal(KrptExecutionMode.Observe, specification.Mode);
        Assert.Equal(KrptAuthorization.Service, specification.Authorization);
        Assert.Equal(KrptKind.Alert, specification.Kind);
        Assert.Equal(KrptRisk.Medium, specification.Risk);
        var handlers = provider.GetServices<IKrptTriggerHandler>().ToArray();
        Assert.Single(handlers.Where(handler => handler.TriggerId == specification.Id));
        var envelope = KrptConformanceTests.EnvelopeFor(specification, KrptExecutionMode.Validate)
            with { CausationId = "worker07-cause" };

        var result = await new KrptDispatcher(registry, handlers).DispatchAsync(envelope);

        Assert.Equal(observed, result.Executed);
        Assert.Equal(observed ? KrptRefusalReason.None : KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(1, calls);
        Assert.DoesNotContain("private-", result.Detail!);
        Assert.Equal(2, sink.Events.Count);
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.TriggerId, audit.TriggerId);
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
        });
        if (observed)
        {
            using var detail = JsonDocument.Parse(result.Detail!);
            Assert.Equal("host-degradation", detail.RootElement.GetProperty("scope").GetString());
            Assert.Equal(status.ToString(), detail.RootElement.GetProperty("status").GetString());
            Assert.Equal(new[] { "alpha-dependency", "zulu-dependency" },
                detail.RootElement.GetProperty("checks").EnumerateArray()
                    .Select(check => check.GetProperty("name").GetString()));
        }
        else
        {
            Assert.Equal("DEGRADATION_NOT_OBSERVED", sink.Events.Last().Status);
        }
    }
}