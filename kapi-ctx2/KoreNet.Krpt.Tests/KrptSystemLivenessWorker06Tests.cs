using System.Collections.Concurrent;
using System.Diagnostics.Metrics;
using System.Reflection;
using System.Text.Json;
using KoreNet.API.Controllers;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemLivenessWorker06Tests
{
    private sealed class AuditSink : IKrptHealthCheckAuditSink
    {
        public ConcurrentQueue<KrptHealthCheckAudit> Events { get; } = new();
        public string? FailOn { get; init; }
        public Func<KrptHealthCheckAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptHealthCheckAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Enqueue(audit);
            if (audit.EventType == FailOn)
                throw new IOException("worker06-private-transport-failure");
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private sealed class FailingLogger : ILogger<KrptSystemHealthCheckHandler>
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter) =>
            throw new IOException("worker06-private-logger-failure");
    }

    private static ServiceProvider Provider(IKrptHealthCheckAuditSink audit)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddSingleton(audit);
        return services.BuildServiceProvider();
    }

    private static KrptEnvelope Envelope(KrptExecutionMode mode = KrptExecutionMode.Validate)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.Get(KrptSystemLivenessHandler.Id);
        return new KrptEnvelope
        {
            TriggerId = spec.Id, KrptId = "worker06-event", Domain = spec.Domain,
            Kind = spec.Kind, Version = registry.SchemaVersion, Risk = spec.Risk,
            Authorization = spec.Authorization, Boundary = spec.Boundary,
            AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
            CorrelationId = "worker06-dispatch-trace", CausationId = "worker06-source-event",
            IdempotencyKey = "worker06-repeat-key", ExecutionMode = mode,
            CreatedAt = DateTimeOffset.UtcNow,
        };
    }

    private static KrptHealthController Controller(ServiceProvider provider, string trace) =>
        new(KrptConformanceTests.LoadRegistry(),
            provider.GetRequiredService<KrptSystemHealthCheckHandler>(),
            provider.GetRequiredService<KrptSystemReadinessHandler>(),
            provider.GetRequiredService<KrptSystemLivenessHandler>())
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext { TraceIdentifier = trace, User = new System.Security.Claims.ClaimsPrincipal(new System.Security.Claims.ClaimsIdentity([new System.Security.Claims.Claim("tenant", "krpt-health-tenant")], "krpt-health-fixture")) },
            },
        };

    [Theory]
    [InlineData("ready")]
    [InlineData("live")]
    [InlineData("untagged")]
    public async Task Controller_process_liveness_excludes_even_failing_dependency_probes(string tag)
    {
        var audit = new AuditSink();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddSingleton<IKrptHealthCheckAuditSink>(audit);
        var calls = 0;
        services.AddHealthChecks().AddCheck("worker06-private-dependency", () =>
        {
            Interlocked.Increment(ref calls);
            return HealthCheckResult.Unhealthy("worker06-private-failure");
        }, tags: tag == "untagged" ? Array.Empty<string>() : new[] { tag });
        using var provider = services.BuildServiceProvider();
        var controller = Controller(provider, "worker06-host-trace");
        controller.Request.Headers["X-Correlation-ID"] = "untrusted-correlation";
        controller.Request.Headers["X-Causation-ID"] = "untrusted-causation";
        var started = DateTimeOffset.UtcNow;

        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        var response = await controller.Liveness(deadline.Token).WaitAsync(deadline.Token);

        var result = Assert.IsType<KrptDispatchResult>(Assert.IsType<OkObjectResult>(response.Result).Value);
        Assert.True(result.Executed);
        Assert.Equal(KrptSystemLivenessHandler.Id, result.TriggerId);
        Assert.Equal("worker06-host-trace", result.CorrelationId);
        Assert.Equal(0, calls);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal("host-process-only", detail.RootElement.GetProperty("scope").GetString());
        Assert.Equal("Healthy", detail.RootElement.GetProperty("status").GetString());
        Assert.Empty(detail.RootElement.GetProperty("checks").EnumerateArray());
        Assert.DoesNotContain("worker06-private", result.Detail!);
        var events = audit.Events.ToArray();
        Assert.Equal(new[] { "krpt.liveness.started", "krpt.liveness.completed" }, events.Select(entry => entry.EventType));
        Assert.Equal(new[] { "CHECKING", "Healthy" }, events.Select(entry => entry.Status));
        Assert.All(events, entry =>
        {
            Assert.Equal(KrptSystemLivenessHandler.Id, entry.TriggerId);
            Assert.Equal("worker06-host-trace", entry.CorrelationId);
            Assert.Equal("worker06-host-trace", entry.CausationId);
            Assert.InRange(entry.TimestampUtc, started, DateTimeOffset.UtcNow);
        });
    }

    [Fact]
    public void Canonical_liveness_defaults_and_endpoint_authorization_metadata_are_preserved()
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(KrptSystemLivenessHandler.Id);
        Assert.Equal("SYSTEM", spec.Domain);
        Assert.Equal(KrptKind.Event, spec.Kind);
        Assert.Equal(KrptRisk.Low, spec.Risk);
        Assert.Equal(KrptAuthorization.Service, spec.Authorization);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.Equal(KrptBoundary.InternalTruth, spec.Boundary);
        Assert.Equal("OPERATIONAL", spec.AuditClassification);
        Assert.Equal("INTERNAL", spec.DataClassification);
        Assert.False(spec.IsGated);
        Assert.False(spec.RequiresExternalAuthority);
        Assert.Equal("ZeroTrust", typeof(KrptHealthController).GetCustomAttribute<AuthorizeAttribute>()!.Policy);
        Assert.Null(typeof(KrptHealthController).GetCustomAttribute<AllowAnonymousAttribute>());
        var endpoint = typeof(KrptHealthController).GetMethod(nameof(KrptHealthController.Liveness))!;
        Assert.Null(endpoint.GetCustomAttribute<AllowAnonymousAttribute>());
        Assert.Equal("/api/krpt/system/liveness", endpoint.GetCustomAttribute<HttpPostAttribute>()!.Template);
        Assert.Equal(typeof(CancellationToken), Assert.Single(endpoint.GetParameters()).ParameterType);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe, KrptRefusalReason.ObserveMode, 0)]
    [InlineData(KrptExecutionMode.LiveExecution, KrptRefusalReason.NotAuthorized, 1)]
    [InlineData(KrptExecutionMode.ControlledExecution, KrptRefusalReason.NotAuthorized, 1)]
    public async Task Dispatcher_refuses_nonvalidation_modes_without_a_success_audit(
        KrptExecutionMode mode, KrptRefusalReason refusal, int expectedAudits)
    {
        var audit = new AuditSink();
        using var provider = Provider(audit);
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(),
            [provider.GetRequiredService<KrptSystemLivenessHandler>()]);

        var result = await dispatcher.DispatchAsync(Envelope(mode));

        Assert.False(result.Executed);
        Assert.Equal(refusal, result.Refusal);
        Assert.Equal(expectedAudits, audit.Events.Count);
        Assert.All(audit.Events, entry =>
        {
            Assert.Equal("krpt.liveness.refused", entry.EventType);
            Assert.Equal("UNSUPPORTED_MODE", entry.Status);
        });
    }

    [Theory]
    [InlineData("krpt.liveness.started", 1)]
    [InlineData("krpt.liveness.completed", 2)]
    public async Task Audit_transport_failure_cannot_return_success_or_blindly_retry(string failOn, int attempts)
    {
        var audit = new AuditSink { FailOn = failOn };
        using var provider = Provider(audit);
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(10));

        var error = await Assert.ThrowsAsync<IOException>(() =>
            Controller(provider, "worker06-audit-failure").Liveness(deadline.Token).WaitAsync(deadline.Token));

        Assert.Equal("System health-check audit publication failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("worker06-private", error.ToString());
        Assert.Equal(attempts, audit.Events.Count);
        Assert.Equal(failOn, audit.Events.Last().EventType);
    }

    [Fact]
    public async Task Precancelled_controller_request_has_no_audit_side_effects()
    {
        var audit = new AuditSink();
        using var provider = Provider(audit);
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Controller(provider, "worker06-cancelled").Liveness(cancellation.Token));

        Assert.Empty(audit.Events);
    }

    [Theory]
    [InlineData("trigger")]
    [InlineData("domain")]
    [InlineData("correlation")]
    [InlineData("event")]
    public async Task Invalid_local_envelope_identity_is_rejected_before_audit(string field)
    {
        var audit = new AuditSink();
        using var provider = Provider(audit);
        var envelope = field switch
        {
            "trigger" => Envelope() with { TriggerId = KrptSystemReadinessHandler.Id },
            "domain" => Envelope() with { Domain = "TREASURY" },
            "correlation" => Envelope() with { CorrelationId = " " },
            "event" => Envelope() with { KrptId = " " },
            _ => throw new ArgumentException("Unknown test field."),
        };

        await Assert.ThrowsAsync<ArgumentException>(() =>
            provider.GetRequiredService<KrptSystemLivenessHandler>().HandleAsync(envelope));

        Assert.Empty(audit.Events);
    }

    [Theory]
    [InlineData("krpt.liveness.started")]
    [InlineData("krpt.liveness.completed")]
    public async Task Cancellation_during_audit_never_returns_success_and_uses_independent_terminal_token(string cancelOn)
    {
        using var cancellation = new CancellationTokenSource();
        var terminalTokenUsable = false;
        var audit = new AuditSink
        {
            OnPublish = (entry, token) =>
            {
                if (entry.EventType == cancelOn) cancellation.Cancel();
                if (entry.Status == "CANCELLED")
                    terminalTokenUsable = token.CanBeCanceled && !token.IsCancellationRequested;
                return Task.CompletedTask;
            },
        };
        using var provider = Provider(audit);

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Controller(provider, "worker06-causal-cancellation").Liveness(cancellation.Token)
                .WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.True(terminalTokenUsable);
        var terminal = audit.Events.Last();
        Assert.Equal("krpt.liveness.failed", terminal.EventType);
        Assert.Equal("CANCELLED", terminal.Status);
        Assert.Equal("worker06-causal-cancellation", terminal.CorrelationId);
        Assert.Equal(terminal.CorrelationId, terminal.CausationId);
    }

    [Fact]
    public async Task Hung_audit_transport_is_bounded_by_request_cancellation()
    {
        using var cancellation = new CancellationTokenSource();
        var pending = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var audit = new AuditSink
        {
            OnPublish = (entry, token) =>
            {
                if (entry.EventType != "krpt.liveness.started") return Task.CompletedTask;
                cancellation.CancelAfter(TimeSpan.FromMilliseconds(100));
                return pending.Task;
            },
        };
        using var provider = Provider(audit);
        try
        {
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                Controller(provider, "worker06-hung-audit").Liveness(cancellation.Token)
                    .WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(new[] { "krpt.liveness.started", "krpt.liveness.failed" },
                audit.Events.Select(entry => entry.EventType));
            Assert.Equal("CANCELLED", audit.Events.Last().Status);
        }
        finally
        {
            pending.TrySetResult();
        }
    }

    [Fact]
    public async Task Logger_failure_emits_sanitized_failure_and_prevents_success()
    {
        var audit = new AuditSink();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddSingleton<IKrptHealthCheckAuditSink>(audit);
        services.AddSingleton<ILogger<KrptSystemHealthCheckHandler>>(new FailingLogger());
        using var provider = services.BuildServiceProvider();

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Controller(provider, "worker06-logger-failure").Liveness(default));

        Assert.Equal("System health-check audit logging failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("worker06-private", error.ToString());
        var failure = Assert.Single(audit.Events);
        Assert.Equal("krpt.liveness.failed", failure.EventType);
        Assert.Equal("LOGGING_FAILED", failure.Status);
        Assert.Equal("worker06-logger-failure", failure.CorrelationId);
    }

    [Fact]
    public async Task Repeated_concurrent_observations_are_fresh_checks_not_durable_deduplication()
    {
        var audit = new AuditSink();
        using var provider = Provider(audit);
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(),
            [provider.GetRequiredService<KrptSystemLivenessHandler>()]);
        var envelope = Envelope();
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(10));

        var results = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ =>
            dispatcher.DispatchAsync(envelope, ct: deadline.Token))).WaitAsync(deadline.Token);

        Assert.All(results, result => Assert.True(result.Executed));
        Assert.Equal(8, audit.Events.Count(entry => entry.EventType == "krpt.liveness.started"));
        Assert.Equal(8, audit.Events.Count(entry => entry.EventType == "krpt.liveness.completed"));
        Assert.All(audit.Events, entry => Assert.Equal(envelope.CausationId, entry.CausationId));
    }

    [Fact]
    public async Task Dispatcher_liveness_metrics_use_trigger_labels_not_request_identity()
    {
        var samples = new ConcurrentQueue<(string Name, KeyValuePair<string, object?>[] Tags)>();
        using var listener = new MeterListener();
        listener.InstrumentPublished = (instrument, current) =>
        {
            if (instrument.Meter.Name == KrptDispatcher.MeterName)
                current.EnableMeasurementEvents(instrument);
        };
        listener.SetMeasurementEventCallback<long>((instrument, value, tags, state) =>
            samples.Enqueue((instrument.Name, tags.ToArray())));
        listener.SetMeasurementEventCallback<double>((instrument, value, tags, state) =>
            samples.Enqueue((instrument.Name, tags.ToArray())));
        listener.Start();
        var audit = new AuditSink();
        using var provider = Provider(audit);

        await Controller(provider, "worker06-private-metric-trace").Liveness(default);

        var liveness = samples.Where(sample => sample.Tags.Any(tag =>
            tag.Key == "trigger.id" && Equals(tag.Value, KrptSystemLivenessHandler.Id))).ToArray();
        Assert.Contains(liveness, sample => sample.Name == "krpt.trigger.count");
        Assert.Contains(liveness, sample => sample.Name == "krpt.success.count");
        Assert.Contains(liveness, sample => sample.Name == "krpt.duration");
        Assert.All(liveness, sample => Assert.All(sample.Tags, tag =>
        {
            Assert.Contains(tag.Key, new[] { "trigger.id", "refusal.reason" });
            Assert.NotEqual("worker06-private-metric-trace", tag.Value);
        }));
    }
}