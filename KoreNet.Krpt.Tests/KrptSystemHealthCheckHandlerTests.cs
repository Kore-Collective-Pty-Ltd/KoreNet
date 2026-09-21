using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemHealthCheckHandlerTests
{
    private sealed class AuditSink : IKrptHealthCheckAuditSink
    {
        public List<KrptHealthCheckAudit> Events { get; } = [];
        public bool Fail { get; set; }
        public Task PublishAsync(KrptHealthCheckAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (Fail) throw new IOException("Audit unavailable");
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    private sealed class Checks(HealthStatus status, bool empty = false, bool fail = false) : HealthCheckService
    {
        public int Calls { get; private set; }
        public override Task<HealthReport> CheckHealthAsync(Func<HealthCheckRegistration, bool>? predicate, CancellationToken cancellationToken = default)
        {
            Calls++;
            cancellationToken.ThrowIfCancellationRequested();
            if (fail) throw new IOException("Private dependency exception");
            var entries = new Dictionary<string, HealthReportEntry>();
            if (!empty)
                entries.Add("dependency", new HealthReportEntry(status, "Private description", TimeSpan.Zero,
                    new Exception("Private exception"), new Dictionary<string, object> { ["secret"] = "Private value" }));
            return Task.FromResult(new HealthReport(entries, TimeSpan.Zero));
        }
    }

    private static KrptEnvelope Envelope(KrptExecutionMode mode = KrptExecutionMode.Validate) =>
        KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(KrptSystemHealthCheckHandler.Id), mode);

    private sealed class CancellingChecks(CancellationTokenSource cancellation, bool returnReport) : HealthCheckService
    {
        public override Task<HealthReport> CheckHealthAsync(Func<HealthCheckRegistration, bool>? predicate, CancellationToken cancellationToken = default)
        {
            cancellation.Cancel();
            if (!returnReport) cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(new HealthReport(new Dictionary<string, HealthReportEntry>(), TimeSpan.Zero));
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Cancellation_during_probe_emits_terminal_failure_with_independent_token(bool returnReport)
    {
        using var cancellation = new CancellationTokenSource();
        var sink = new AuditSink();
        var handler = new KrptSystemHealthCheckHandler(new CancellingChecks(cancellation, returnReport), sink,
            NullLogger<KrptSystemHealthCheckHandler>.Instance);
        var envelope = Envelope();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => handler.HandleAsync(envelope, cancellation.Token));
        Assert.Equal(new[] { "krpt.healthcheck.started", "krpt.healthcheck.failed" }, sink.Events.Select(audit => audit.EventType));
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
        Assert.Equal(envelope.CorrelationId, sink.Events[^1].CorrelationId);
    }

    [Theory]
    [InlineData(HealthStatus.Healthy, false)]
    [InlineData(HealthStatus.Degraded, true)]
    [InlineData(HealthStatus.Unhealthy, true)]
    public async Task Degraded_assertion_requires_actual_nonhealthy_checks(HealthStatus status, bool supported)
    {
        var checks = new Checks(status);
        var sink = new AuditSink();
        var handler = new KrptSystemDegradedHandler(Handler(checks, sink));
        var registry = KrptConformanceTests.LoadRegistry();
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(handler.TriggerId), KrptExecutionMode.Validate);
        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope);
        Assert.Equal(supported, result.Executed);
        Assert.Equal(supported ? KrptRefusalReason.None : KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(1, checks.Calls);
        Assert.DoesNotContain("Private", result.Detail!);
        Assert.Equal(new[] { "krpt.degraded.started", supported ? "krpt.degraded.failed" : "krpt.degraded.refused" },
            sink.Events.Select(audit => audit.EventType));
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(handler.TriggerId, audit.TriggerId);
        });
        Assert.Equal(supported ? status.ToString() : "DEGRADATION_NOT_OBSERVED", sink.Events[^1].Status);
    }

    [Theory]
    [InlineData(true, false)]
    [InlineData(false, true)]
    public async Task Degraded_assertion_does_not_infer_degradation_from_missing_or_failed_probes(bool empty, bool fail)
    {
        var sink = new AuditSink();
        var handler = new KrptSystemDegradedHandler(Handler(new Checks(HealthStatus.Healthy, empty, fail), sink));
        var envelope = KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(handler.TriggerId), KrptExecutionMode.Validate);
        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(envelope));
        Assert.DoesNotContain("Private", failure.ToString());
        Assert.Equal("CHECK_FAILED", sink.Events[^1].Status);
        Assert.Equal("krpt.degraded.failed", sink.Events[^1].EventType);
    }

    [Fact]
    public async Task Degraded_assertion_requires_audit_before_probing()
    {
        var checks = new Checks(HealthStatus.Degraded);
        var handler = new KrptSystemDegradedHandler(Handler(checks, new AuditSink { Fail = true }));
        var envelope = KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(handler.TriggerId), KrptExecutionMode.Validate);
        await Assert.ThrowsAsync<IOException>(() => handler.HandleAsync(envelope));
        Assert.Equal(0, checks.Calls);
    }

    [Fact]
    public async Task Degraded_assertion_rejects_changed_catalog_metadata_before_probing()
    {
        var checks = new Checks(HealthStatus.Degraded);
        var sink = new AuditSink();
        var handler = new KrptSystemDegradedHandler(Handler(checks, sink));
        var envelope = KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(handler.TriggerId), KrptExecutionMode.Validate);
        foreach (var invalid in new[]
        {
            envelope with { Kind = KrptKind.Command }, envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            envelope with { Risk = KrptRisk.Low }, envelope with { Authorization = KrptAuthorization.None },
            envelope with { Version = "2.0.0" }, envelope with { AuditClassification = "FINANCIAL" },
            envelope with { DataClassification = null }, envelope with { TriggerId = KrptSystemHealthCheckHandler.Id },
            envelope with { Domain = "OTHER" }, envelope with { CorrelationId = "" },
        })
            await Assert.ThrowsAsync<ArgumentException>(() => handler.HandleAsync(invalid));
        Assert.Equal(0, checks.Calls);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Degraded_probe_cancellation_uses_independent_terminal_audit(bool returnReport)
    {
        using var cancellation = new CancellationTokenSource();
        var sink = new AuditSink();
        var checks = new KrptSystemHealthCheckHandler(new CancellingChecks(cancellation, returnReport), sink,
            NullLogger<KrptSystemHealthCheckHandler>.Instance);
        var handler = new KrptSystemDegradedHandler(checks);
        var envelope = KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(handler.TriggerId), KrptExecutionMode.Validate);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => handler.HandleAsync(envelope, cancellation.Token));
        Assert.Equal("krpt.degraded.failed", sink.Events[^1].EventType);
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
    }

    private static KrptSystemHealthCheckHandler Handler(Checks checks, AuditSink sink) =>
        new(checks, sink, NullLogger<KrptSystemHealthCheckHandler>.Instance);

    [Theory]
    [InlineData(HealthStatus.Healthy)]
    [InlineData(HealthStatus.Degraded)]
    [InlineData(HealthStatus.Unhealthy)]
    public async Task Dispatcher_runs_real_checks_and_reports_status_without_private_details(HealthStatus status)
    {
        var checks = new Checks(status);
        var sink = new AuditSink();
        var envelope = Envelope();
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [Handler(checks, sink)]);

        var result = await dispatcher.DispatchAsync(envelope);

        Assert.True(result.Executed);
        Assert.Equal(1, checks.Calls);
        using var details = JsonDocument.Parse(result.Detail!);
        Assert.Equal(status.ToString(), details.RootElement.GetProperty("status").GetString());
        Assert.DoesNotContain("Private", result.Detail!);
        Assert.Equal(2, sink.Events.Count);
        Assert.All(sink.Events, audit => Assert.Equal(envelope.CorrelationId, audit.CorrelationId));
        Assert.Equal(status.ToString(), sink.Events[^1].Status);
        Assert.Equal(status == HealthStatus.Healthy ? "krpt.healthcheck.completed" : "krpt.healthcheck.failed", sink.Events[^1].EventType);
        Assert.Single(dispatcher.ImplementedTriggerIds);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    public async Task Unsupported_modes_do_not_run_checks(KrptExecutionMode mode)
    {
        var checks = new Checks(HealthStatus.Healthy);
        var sink = new AuditSink();
        var result = await Handler(checks, sink).HandleAsync(Envelope(mode));
        Assert.False(result.Executed);
        Assert.Equal(0, checks.Calls);
        Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
    }

    [Fact]
    public async Task Observe_dispatch_never_invokes_the_handler()
    {
        var checks = new Checks(HealthStatus.Healthy);
        var sink = new AuditSink();
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [Handler(checks, sink)]);
        Assert.Equal(KrptRefusalReason.ObserveMode, (await dispatcher.DispatchAsync(Envelope(KrptExecutionMode.Observe))).Refusal);
        Assert.Equal(0, checks.Calls);
    }

    [Theory]
    [InlineData(true, false)]
    [InlineData(false, true)]
    public async Task Empty_or_failed_checks_emit_failure_and_never_return_success(bool empty, bool fail)
    {
        var sink = new AuditSink();
        await Assert.ThrowsAnyAsync<Exception>(() => Handler(new Checks(HealthStatus.Healthy, empty, fail), sink).HandleAsync(Envelope()));
        Assert.Equal("CHECK_FAILED", sink.Events[^1].Status);
    }

    [Fact]
    public async Task Audit_failure_prevents_check_execution()
    {
        var checks = new Checks(HealthStatus.Healthy);
        await Assert.ThrowsAsync<IOException>(() => Handler(checks, new AuditSink { Fail = true }).HandleAsync(Envelope()));
        Assert.Equal(0, checks.Calls);
    }

    [Fact]
    public async Task Missing_identity_is_rejected()
    {
        var checks = new Checks(HealthStatus.Healthy);
        await Assert.ThrowsAsync<ArgumentException>(() => Handler(checks, new AuditSink()).HandleAsync(Envelope() with { CorrelationId = "" }));
        Assert.Equal(0, checks.Calls);
    }

    [Fact]
    public void Registration_is_idempotent_and_requires_an_audit_sink()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddKrptSystemHealthCheck();
        using var missingSink = services.BuildServiceProvider();
        Assert.Throws<InvalidOperationException>(() => missingSink.GetServices<IKrptTriggerHandler>().ToArray());
        services.AddSingleton<IKrptHealthCheckAuditSink>(new AuditSink());
        using var provider = services.BuildServiceProvider();
        var handlers = provider.GetServices<IKrptTriggerHandler>().ToArray();
        Assert.Equal(4, handlers.Length);
        Assert.Equal(4, handlers.Select(handler => handler.TriggerId).Distinct().Count());
        Assert.Contains(handlers, handler => handler is KrptSystemHealthCheckHandler);
        Assert.Contains(handlers, handler => handler is KrptSystemDegradedHandler);
    }

    [Theory]
    [InlineData(KrptSystemReadinessHandler.Id, true, 1, 0, "Degraded")]
    [InlineData(KrptSystemLivenessHandler.Id, true, 0, 0, "Healthy")]
    [InlineData(KrptSystemLivenessHandler.Id, false, 0, 0, "Healthy")]
    public async Task Specialized_handlers_execute_only_their_configured_probe_set(
        string triggerId, bool registerReady, int expectedReady, int expectedOther, string expectedStatus)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var readyCalls = 0;
        var otherCalls = 0;
        if (registerReady)
            services.AddHealthChecks().AddCheck("ready-probe", () =>
            {
                readyCalls++;
                return HealthCheckResult.Degraded();
            }, tags: ["ready"]);
        services.AddHealthChecks().AddCheck("other-probe", () =>
        {
            otherCalls++;
            return HealthCheckResult.Unhealthy();
        });
        var sink = new AuditSink();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        using var provider = services.BuildServiceProvider();
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry, provider.GetServices<IKrptTriggerHandler>());
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(triggerId), KrptExecutionMode.Validate);
        var result = await dispatcher.DispatchAsync(envelope);
        Assert.True(result.Executed);
        Assert.Equal(expectedReady, readyCalls);
        Assert.Equal(expectedOther, otherCalls);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(expectedStatus, detail.RootElement.GetProperty("status").GetString());
        Assert.All(sink.Events, audit => Assert.Equal(triggerId, audit.TriggerId));
        Assert.Equal(2, sink.Events.Count);
    }

    [Fact]
    public async Task Readiness_tag_casing_matches_the_registered_collection_contains_predicate()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var lowercaseCalls = 0;
        var uppercaseCalls = 0;
        services.AddHealthChecks().AddCheck("lowercase-probe", () =>
        {
            Interlocked.Increment(ref lowercaseCalls);
            return HealthCheckResult.Healthy();
        }, tags: ["ready"]);
        services.AddHealthChecks().AddCheck("uppercase-probe", () =>
        {
            Interlocked.Increment(ref uppercaseCalls);
            return HealthCheckResult.Unhealthy();
        }, tags: ["Ready"]);
        services.AddSingleton<IKrptHealthCheckAuditSink>(new AuditSink());
        using var provider = services.BuildServiceProvider();
        var registrations = provider.GetRequiredService<Microsoft.Extensions.Options.IOptions<HealthCheckServiceOptions>>()
            .Value.Registrations;
        var expectedNames = registrations.Where(registration => registration.Tags.Contains("ready"))
            .Select(registration => registration.Name).OrderBy(name => name, StringComparer.Ordinal).ToArray();
        var handler = provider.GetRequiredService<KrptSystemReadinessHandler>();
        var registry = KrptConformanceTests.LoadRegistry();
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(handler.TriggerId), KrptExecutionMode.Validate);

        var result = await handler.HandleAsync(envelope).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        Assert.Equal(1, lowercaseCalls);
        Assert.Equal(expectedNames.Contains("uppercase-probe") ? 1 : 0, uppercaseCalls);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(expectedNames, detail.RootElement.GetProperty("checks").EnumerateArray()
            .Select(check => check.GetProperty("name").GetString()).ToArray());
        Assert.Equal(expectedNames.Contains("uppercase-probe") ? "Unhealthy" : "Healthy",
            detail.RootElement.GetProperty("status").GetString());
    }

    [Fact]
    public async Task Readiness_without_ready_tagged_checks_fails_instead_of_claiming_ready()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var sink = new AuditSink();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        using var provider = services.BuildServiceProvider();
        var handler = provider.GetRequiredService<KrptSystemReadinessHandler>();
        var registry = KrptConformanceTests.LoadRegistry();
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(handler.TriggerId), KrptExecutionMode.Validate);
        await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(envelope));
        Assert.Equal("krpt.readiness.failed", sink.Events[^1].EventType);
    }

    [Theory]
    [InlineData(KrptSystemReadinessHandler.Id)]
    [InlineData(KrptSystemLivenessHandler.Id)]
    [InlineData(KrptSystemDegradedHandler.Id)]
    public async Task Specialized_handlers_preserve_observe_and_refuse_live_execution(string triggerId)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        var sink = new AuditSink();
        services.AddSingleton<IKrptHealthCheckAuditSink>(sink);
        using var provider = services.BuildServiceProvider();
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry, provider.GetServices<IKrptTriggerHandler>());
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(triggerId), KrptExecutionMode.Observe);
        Assert.Equal(KrptRefusalReason.ObserveMode, (await dispatcher.DispatchAsync(envelope)).Refusal);
        Assert.Empty(sink.Events);
        var refused = await dispatcher.DispatchAsync(envelope with { ExecutionMode = KrptExecutionMode.LiveExecution });
        Assert.False(refused.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, refused.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
    }

    [Fact]
    public void Registered_coverage_matches_exact_canonical_ids_not_catalog_declarations()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKrptSystemHealthCheck();
        services.AddSingleton<IKrptHealthCheckAuditSink>(new AuditSink());
        using var provider = services.BuildServiceProvider();
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry, provider.GetServices<IKrptTriggerHandler>());
        Assert.Equal(new[] { KrptSystemDegradedHandler.Id, KrptSystemHealthCheckHandler.Id, KrptSystemLivenessHandler.Id, KrptSystemReadinessHandler.Id },
            dispatcher.ImplementedTriggerIds.OrderBy(id => id, StringComparer.Ordinal));
        Assert.Equal(registry.Count - 4, dispatcher.UnimplementedTriggerIds.Count);
    }
}