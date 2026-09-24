using System.Collections.Concurrent;
using System.Reflection;
using System.Text.Json;
using KoreNet.API.Controllers;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemReadinessWorker05Tests
{
    private sealed class AuditSink : IKrptHealthCheckAuditSink
    {
        public ConcurrentQueue<KrptHealthCheckAudit> Events { get; } = new();
        public string? FailAt { get; init; }

        public Task PublishAsync(KrptHealthCheckAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (audit.EventType == FailAt)
                throw new IOException("worker05-private-transport-detail");
            Events.Enqueue(audit);
            return Task.CompletedTask;
        }
    }

    private static ServiceProvider Provider(AuditSink sink, Action<IHealthChecksBuilder> configure)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddKrptSystemHealthCheck();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        configure(services.AddHealthChecks());
        return services.BuildServiceProvider();
    }

    private static KrptHealthController Controller(ServiceProvider provider, string trace = "worker05-trace") =>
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

    private static KrptEnvelope Envelope(KrptExecutionMode mode = KrptExecutionMode.Validate) =>
        KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(KrptSystemReadinessHandler.Id), mode);

    private sealed class BlockingCheck(TaskCompletionSource entered) : IHealthCheck
    {
        public async Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken cancellationToken = default)
        {
            entered.TrySetResult();
            await Task.Delay(Timeout.InfiniteTimeSpan, cancellationToken);
            return HealthCheckResult.Healthy();
        }
    }

    [Fact]
    public void Endpoint_preserves_ZeroTrust_and_accepts_no_caller_written_envelope()
    {
        var controller = typeof(KrptHealthController);
        var action = controller.GetMethod(nameof(KrptHealthController.Readiness))!;
        Assert.Equal("ZeroTrust", controller.GetCustomAttribute<AuthorizeAttribute>()!.Policy);
        Assert.Null(controller.GetCustomAttribute<AllowAnonymousAttribute>());
        Assert.Null(action.GetCustomAttribute<AllowAnonymousAttribute>());
        Assert.Equal("/api/krpt/system/readiness", action.GetCustomAttribute<HttpPostAttribute>()!.Template);
        Assert.Equal(typeof(CancellationToken), Assert.Single(action.GetParameters()).ParameterType);
        var spec = KrptConformanceTests.LoadRegistry().Get(KrptSystemReadinessHandler.Id);
        Assert.Equal(KrptKind.Event, spec.Kind);
        Assert.Equal(KrptRisk.Low, spec.Risk);
        Assert.Equal(KrptAuthorization.Service, spec.Authorization);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.Equal(KrptBoundary.InternalTruth, spec.Boundary);
    }

    [Theory]
    [InlineData(HealthStatus.Healthy)]
    [InlineData(HealthStatus.Degraded)]
    [InlineData(HealthStatus.Unhealthy)]
    public async Task Readiness_matches_actual_ready_probe_selection_and_status(HealthStatus status)
    {
        var sink = new AuditSink();
        var ignoredCalls = 0;
        using var provider = Provider(sink, checks =>
        {
            checks.AddCheck("z-ready", () => new HealthCheckResult(status, "worker05-private-description",
                new IOException("worker05-private-exception"),
                new Dictionary<string, object> { ["credential"] = "worker05-private-data" }), tags: ["ready"]);
            checks.AddCheck("a-ready", () => HealthCheckResult.Healthy(), tags: ["READY"]);
            checks.AddCheck("unrelated", () =>
            {
                Interlocked.Increment(ref ignoredCalls);
                return HealthCheckResult.Unhealthy();
            }, tags: ["live"]);
        });
        var probe = await provider.GetRequiredService<HealthCheckService>()
            .CheckHealthAsync(registration => registration.Tags.Contains("ready"));

        var result = Result(await Controller(provider).Readiness(default));

        Assert.True(result.Executed);
        Assert.Equal(KrptSystemReadinessHandler.Id, result.TriggerId);
        Assert.Equal("worker05-trace", result.CorrelationId);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal("host-readiness", detail.RootElement.GetProperty("scope").GetString());
        Assert.Equal(probe.Status.ToString(), detail.RootElement.GetProperty("status").GetString());
        Assert.Equal(probe.Entries.Keys.OrderBy(name => name, StringComparer.Ordinal),
            detail.RootElement.GetProperty("checks").EnumerateArray().Select(check => check.GetProperty("name").GetString()));
        Assert.Equal(0, ignoredCalls);
        Assert.DoesNotContain("worker05-private", result.Detail!);
        var audits = sink.Events.ToArray();
        Assert.Equal(new[] { "krpt.readiness.started", status == HealthStatus.Healthy ? "krpt.readiness.completed" : "krpt.readiness.failed" },
            audits.Select(audit => audit.EventType));
        Assert.All(audits, audit =>
        {
            Assert.Equal(result.CorrelationId, audit.CorrelationId);
            Assert.Equal(result.CorrelationId, audit.CausationId);
            Assert.Equal(result.TriggerId, audit.TriggerId);
        });
        Assert.Single(provider.GetServices<IKrptTriggerHandler>().Where(handler => handler.TriggerId == KrptSystemReadinessHandler.Id));
    }

    [Fact]
    public async Task Missing_ready_checks_is_unknown_not_an_empty_healthy_result()
    {
        var sink = new AuditSink();
        using var provider = Provider(sink, checks => checks.AddCheck("live-only", () => HealthCheckResult.Healthy(), tags: ["live"]));

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() => Controller(provider).Readiness(default));

        Assert.Equal("System health checks failed.", failure.Message);
        Assert.Equal("CHECK_FAILED", sink.Events.Last().Status);
        Assert.Equal("krpt.readiness.failed", sink.Events.Last().EventType);
        Assert.DoesNotContain(sink.Events, audit => audit.EventType == "krpt.readiness.completed");
    }

    [Fact]
    public async Task Repeated_request_reprobes_instead_of_reusing_stale_healthy_evidence()
    {
        var calls = 0;
        using var provider = Provider(new AuditSink(), checks => checks.AddCheck("changing-ready", () =>
            Interlocked.Increment(ref calls) == 1 ? HealthCheckResult.Healthy() : HealthCheckResult.Unhealthy(), tags: ["ready"]));
        var controller = Controller(provider);

        var first = Result(await controller.Readiness(default));
        var second = Result(await controller.Readiness(default));

        Assert.Equal(2, calls);
        using var firstDetail = JsonDocument.Parse(first.Detail!);
        using var secondDetail = JsonDocument.Parse(second.Detail!);
        Assert.Equal("Healthy", firstDetail.RootElement.GetProperty("status").GetString());
        Assert.Equal("Unhealthy", secondDetail.RootElement.GetProperty("status").GetString());
    }

    [Theory]
    [InlineData("krpt.readiness.started", 0)]
    [InlineData("krpt.readiness.completed", 1)]
    public async Task Audit_failure_never_returns_success(string failAt, int expectedCalls)
    {
        var calls = 0;
        using var provider = Provider(new AuditSink { FailAt = failAt }, checks => checks.AddCheck("ready", () =>
        {
            Interlocked.Increment(ref calls);
            return HealthCheckResult.Healthy();
        }, tags: ["ready"]));

        var failure = await Assert.ThrowsAsync<IOException>(() => Controller(provider).Readiness(default));

        Assert.Equal(expectedCalls, calls);
        Assert.DoesNotContain("worker05-private", failure.ToString());
    }

    [Fact]
    public async Task Probe_exception_is_observed_unhealthy_not_failed_evaluation_or_private_output()
    {
        var sink = new AuditSink();
        using var provider = Provider(sink, checks => checks.AddCheck("throwing-ready",
            () => throw new IOException("worker05-private-probe-error"), tags: ["ready"]));

        var result = Result(await Controller(provider).Readiness(default));

        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal("Unhealthy", detail.RootElement.GetProperty("status").GetString());
        Assert.DoesNotContain("worker05-private", result.Detail!);
        Assert.Equal("Unhealthy", sink.Events.Last().Status);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    public async Task Unsupported_modes_cannot_probe(KrptExecutionMode mode)
    {
        var calls = 0;
        using var provider = Provider(new AuditSink(), checks => checks.AddCheck("ready", () =>
        {
            Interlocked.Increment(ref calls);
            return HealthCheckResult.Healthy();
        }, tags: ["ready"]));
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry, provider.GetServices<IKrptTriggerHandler>());

        var result = await dispatcher.DispatchAsync(Envelope(mode));

        Assert.False(result.Executed);
        Assert.Equal(0, calls);
        Assert.Equal(mode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, result.Refusal);
    }

    [Fact]
    public async Task Already_cancelled_request_never_starts_probe_or_audit()
    {
        var sink = new AuditSink();
        var calls = 0;
        using var provider = Provider(sink, checks => checks.AddCheck("ready", () =>
        {
            Interlocked.Increment(ref calls);
            return HealthCheckResult.Healthy();
        }, tags: ["ready"]));
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Controller(provider).Readiness(cancellation.Token));

        Assert.Equal(0, calls);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task Cancellation_during_ready_probe_is_audited_without_success()
    {
        var entered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink();
        using var provider = Provider(sink, checks => checks.AddCheck("blocked-ready", new BlockingCheck(entered), tags: ["ready"]));
        using var cancellation = new CancellationTokenSource();
        var pending = Controller(provider).Readiness(cancellation.Token);
        try
        {
            await entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
        }
        finally
        {
            cancellation.Cancel();
        }

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => pending.WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.Equal("CANCELLED", sink.Events.Last().Status);
        Assert.Equal("krpt.readiness.failed", sink.Events.Last().EventType);
        Assert.DoesNotContain(sink.Events, audit => audit.EventType == "krpt.readiness.completed");
    }

    [Fact]
    public async Task Configured_probe_timeout_returns_observed_unhealthy()
    {
        var entered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        using var provider = Provider(new AuditSink(), checks => checks.AddCheck("timeout-ready", new BlockingCheck(entered),
            failureStatus: HealthStatus.Unhealthy, tags: ["ready"], timeout: TimeSpan.FromMilliseconds(50)));

        var result = Result(await Controller(provider).Readiness(default).WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.True(entered.Task.IsCompletedSuccessfully);
        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal("Unhealthy", detail.RootElement.GetProperty("status").GetString());
    }

    [Fact]
    public async Task Concurrent_requests_preserve_separate_causal_identity()
    {
        var sink = new AuditSink();
        var calls = 0;
        using var provider = Provider(sink, checks => checks.AddCheck("ready", () =>
        {
            Interlocked.Increment(ref calls);
            return HealthCheckResult.Healthy();
        }, tags: ["ready"]));
        var traces = new[] { "worker05-first", "worker05-second" };

        var responses = await Task.WhenAll(traces.Select(trace => Controller(provider, trace).Readiness(default)));

        Assert.Equal(2, calls);
        Assert.Equal(traces, responses.Select(response => Result(response).CorrelationId));
        foreach (var trace in traces)
        {
            var audits = sink.Events.Where(audit => audit.CorrelationId == trace).ToArray();
            Assert.Equal(new[] { "krpt.readiness.started", "krpt.readiness.completed" }, audits.Select(audit => audit.EventType));
            Assert.All(audits, audit => Assert.Equal(trace, audit.CausationId));
        }
    }

    [Theory]
    [InlineData("kind")]
    [InlineData("risk")]
    [InlineData("authorization")]
    [InlineData("boundary")]
    [InlineData("version")]
    [InlineData("auditClassification")]
    [InlineData("dataClassification")]
    [Trait("Category", "CoordinatorPatchRequired")]
    public async Task Changed_policy_metadata_is_rejected_before_probing(string field)
    {
        var calls = 0;
        var sink = new AuditSink();
        using var provider = Provider(sink, checks => checks.AddCheck("ready", () =>
        {
            Interlocked.Increment(ref calls);
            return HealthCheckResult.Healthy();
        }, tags: ["ready"]));
        var envelope = Envelope();
        var invalid = field switch
        {
            "kind" => envelope with { Kind = KrptKind.Command },
            "risk" => envelope with { Risk = KrptRisk.High },
            "authorization" => envelope with { Authorization = KrptAuthorization.None },
            "boundary" => envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            "version" => envelope with { Version = "2.0.0" },
            "auditClassification" => envelope with { AuditClassification = "FINANCIAL" },
            "dataClassification" => envelope with { DataClassification = null },
            _ => throw new ArgumentOutOfRangeException(nameof(field)),
        };
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), provider.GetServices<IKrptTriggerHandler>());

        await Assert.ThrowsAsync<ArgumentException>(() => dispatcher.DispatchAsync(invalid));

        Assert.Equal(0, calls);
        Assert.Empty(sink.Events);
    }
}