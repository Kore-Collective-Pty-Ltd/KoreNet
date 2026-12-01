using System.Collections.Concurrent;
using System.Reflection;
using System.Text.Json;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemHealthcheckWorker04RegressionTests
{
    private sealed class Publisher(Func<CancellationToken, Task> publish) : IEventPublisher
    {
        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default) => publish(ct);
        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(true);
    }

    [Theory]
    [InlineData("pre-cancelled")]
    [InlineData("bus-pending")]
    [InlineData("bus-completed")]
    [InlineData("teams-pending")]
    public async Task Audit_sink_cancellation_stops_uncooperative_transport_waits(string phase)
    {
        using var caller = new CancellationTokenSource();
        var pendingBus = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var busCalls = 0;
        var teamsCalls = 0;
        var publisher = new Publisher(_ =>
        {
            Interlocked.Increment(ref busCalls);
            if (phase == "teams-pending") return Task.CompletedTask;
            caller.Cancel();
            return phase == "bus-completed" ? Task.CompletedTask : pendingBus.Task;
        });
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptValidationRuntimeTests.PendingTeamsProxy>();
        var proxy = (KrptValidationRuntimeTests.PendingTeamsProxy)(object)teams;
        proxy.OnSend = () =>
        {
            Interlocked.Increment(ref teamsCalls);
            caller.Cancel();
        };
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Krpt:HealthCheck:TeamsChannelId"] = "worker04-offline-channel",
        }).Build();
        var sink = new KrptHealthCheckAuditSink(publisher, teams, config);
        var audit = new KrptHealthCheckAudit("krpt.healthcheck.failed", "worker04-correlation", "worker04-cause",
            DateTimeOffset.UtcNow, KrptSystemHealthCheckHandler.Id, "Unhealthy");
        if (phase == "pre-cancelled") caller.Cancel();
        try
        {
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                sink.PublishAsync(audit, caller.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(caller.Token, error.CancellationToken);
            Assert.Equal(phase == "pre-cancelled" ? 0 : 1, busCalls);
            Assert.Equal(phase == "teams-pending" ? 1 : 0, teamsCalls);
        }
        finally
        {
            pendingBus.TrySetResult();
            proxy.Pending.TrySetResult(true);
        }
    }

    private sealed class AuditSink : IKrptHealthCheckAuditSink
    {
        public ConcurrentQueue<KrptHealthCheckAudit> Events { get; } = new();
        public string? FailEvent { get; init; }

        public Task PublishAsync(KrptHealthCheckAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Enqueue(audit);
            if (audit.EventType == FailEvent)
                throw new IOException("worker04-private-audit-detail");
            return Task.CompletedTask;
        }
    }

    private static ServiceProvider Runtime(AuditSink sink, Action<IHealthChecksBuilder>? configure = null)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        configure?.Invoke(services.AddHealthChecks());
        return services.BuildServiceProvider();
    }

    private static KrptHealthController Controller(ServiceProvider provider, string trace = "worker04-server-trace") =>
        new(KrptConformanceTests.LoadRegistry(), provider.GetRequiredService<KrptSystemHealthCheckHandler>(),
            provider.GetRequiredService<KrptSystemReadinessHandler>(), provider.GetRequiredService<KrptSystemLivenessHandler>())
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext { TraceIdentifier = trace, User = new System.Security.Claims.ClaimsPrincipal(new System.Security.Claims.ClaimsIdentity([new System.Security.Claims.Claim("tenant", "krpt-health-tenant")], "krpt-health-fixture")) },
            },
        };

    private static KrptDispatchResult Result(ActionResult<KrptDispatchResult> response) =>
        Assert.IsType<KrptDispatchResult>(Assert.IsType<OkObjectResult>(response.Result).Value);

    [Theory]
    [InlineData(HealthStatus.Healthy)]
    [InlineData(HealthStatus.Degraded)]
    [InlineData(HealthStatus.Unhealthy)]
    public async Task Host_evaluation_preserves_worst_status_includes_all_tags_and_redacts_probe_details(HealthStatus status)
    {
        var sink = new AuditSink();
        using var provider = Runtime(sink, checks =>
        {
            checks.AddCheck("z-ready", () => new HealthCheckResult(status, "worker04-private-description",
                new IOException("worker04-private-exception"),
                new Dictionary<string, object> { ["credential"] = "worker04-private-value" }), tags: ["ready"]);
            checks.AddCheck("a-untagged", () => HealthCheckResult.Healthy());
            checks.AddCheck("m-live", () => HealthCheckResult.Healthy(), tags: ["live"]);
        });
        var controller = Controller(provider);
        controller.Request.Headers["X-Correlation-ID"] = "worker04-caller-untrusted";
        var before = DateTimeOffset.UtcNow;

        var result = Result(await controller.Check(default));

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        Assert.Equal(KrptSystemHealthCheckHandler.Id, result.TriggerId);
        Assert.Equal("worker04-server-trace", result.CorrelationId);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal("host", detail.RootElement.GetProperty("scope").GetString());
        Assert.Equal(status.ToString(), detail.RootElement.GetProperty("status").GetString());
        var entries = detail.RootElement.GetProperty("checks").EnumerateArray().ToArray();
        Assert.Equal(new[] { "a-untagged", "m-live", "z-ready" },
            entries.Select(entry => entry.GetProperty("name").GetString()));
        Assert.All(entries, entry => Assert.Equal(new[] { "name", "status" },
            entry.EnumerateObject().Select(property => property.Name)));
        Assert.DoesNotContain("worker04-private", result.Detail!);
        Assert.Equal(new[] { "krpt.healthcheck.started", status == HealthStatus.Healthy
            ? "krpt.healthcheck.completed" : "krpt.healthcheck.failed" }, sink.Events.Select(audit => audit.EventType));
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(result.CorrelationId, audit.CorrelationId);
            Assert.Equal(result.CorrelationId, audit.CausationId);
            Assert.Equal(result.TriggerId, audit.TriggerId);
            Assert.InRange(audit.TimestampUtc, before, DateTimeOffset.UtcNow);
            Assert.DoesNotContain("worker04-private", JsonSerializer.Serialize(audit));
        });
    }

    [Fact]
    public async Task Missing_checks_are_unknown_not_a_successful_healthy_observation()
    {
        var sink = new AuditSink();
        using var provider = Runtime(sink);

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => Controller(provider).Check(default));

        Assert.Equal("System health checks failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.Equal(new[] { "CHECKING", "CHECK_FAILED" }, sink.Events.Select(audit => audit.Status));
    }

    [Fact]
    public async Task Repeated_requests_observe_current_checks_instead_of_replaying_old_health()
    {
        var sink = new AuditSink();
        var calls = 0;
        using var provider = Runtime(sink, checks => checks.AddCheck("changing-probe", () =>
            Interlocked.Increment(ref calls) == 1 ? HealthCheckResult.Healthy() : HealthCheckResult.Unhealthy()));
        var controller = Controller(provider);

        using var first = JsonDocument.Parse(Result(await controller.Check(default)).Detail!);
        using var second = JsonDocument.Parse(Result(await controller.Check(default)).Detail!);

        Assert.Equal("Healthy", first.RootElement.GetProperty("status").GetString());
        Assert.Equal("Unhealthy", second.RootElement.GetProperty("status").GetString());
        Assert.Equal(2, calls);
        Assert.Equal(4, sink.Events.Count);
    }

    [Fact]
    public async Task Concurrent_requests_keep_independent_server_correlation_chains()
    {
        var sink = new AuditSink();
        var calls = 0;
        using var provider = Runtime(sink, checks => checks.AddCheck("local-probe", () =>
        {
            Interlocked.Increment(ref calls);
            return HealthCheckResult.Healthy();
        }));
        var traces = new[] { "worker04-request-one", "worker04-request-two" };

        var responses = await Task.WhenAll(traces.Select(trace => Controller(provider, trace).Check(default)));

        Assert.Equal(traces, responses.Select(response => Result(response).CorrelationId));
        Assert.Equal(2, calls);
        foreach (var trace in traces)
        {
            var chain = sink.Events.Where(audit => audit.CorrelationId == trace).ToArray();
            Assert.Equal(new[] { "krpt.healthcheck.started", "krpt.healthcheck.completed" }, chain.Select(audit => audit.EventType));
            Assert.All(chain, audit => Assert.Equal(trace, audit.CausationId));
        }
    }

    [Theory]
    [InlineData("krpt.healthcheck.started", 0)]
    [InlineData("krpt.healthcheck.completed", 1)]
    public async Task Audit_failure_never_returns_success_or_retries_a_probe(string failEvent, int expectedCalls)
    {
        var sink = new AuditSink { FailEvent = failEvent };
        var calls = 0;
        using var provider = Runtime(sink, checks => checks.AddCheck("local-probe", () =>
        {
            calls++;
            return HealthCheckResult.Healthy();
        }));

        var error = await Assert.ThrowsAsync<IOException>(() => Controller(provider).Check(default));

        Assert.Equal(expectedCalls, calls);
        Assert.Equal("System health-check audit publication failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("worker04-private", error.ToString());
    }

    [Fact]
    public async Task Precancelled_request_does_not_probe_or_claim_completion()
    {
        var sink = new AuditSink();
        var calls = 0;
        using var provider = Runtime(sink, checks => checks.AddCheck("local-probe", () =>
        {
            calls++;
            return HealthCheckResult.Healthy();
        }));
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Controller(provider).Check(cancellation.Token));

        Assert.Equal(0, calls);
        Assert.DoesNotContain(sink.Events, audit => audit.EventType == "krpt.healthcheck.completed");
    }
}