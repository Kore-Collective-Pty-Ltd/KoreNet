using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemRecoveryHandlerTests
{
    private static KrptSystemRecoveryContext Context() => new("tenant-08", "system-08", "sentinel-service",
        "event-08", "correlation-08", "cause-08", "receipt-08", DateTimeOffset.UtcNow);
    private sealed class Probe(params HealthStatus[] statuses) : IHealthCheck
    {
        private int _calls;
        public int Calls => _calls;
        /// <summary>Runs on each probe with its zero-based call index.</summary>
        public Action<int>? OnCall { get; init; }
        public Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            var index = Interlocked.Increment(ref _calls) - 1;
            OnCall?.Invoke(index);
            return Task.FromResult(new HealthCheckResult(statuses[Math.Min(index, statuses.Length - 1)],
                "sensitive-description", data: new Dictionary<string, object> { ["secret"] = "never-export" }));
        }
    }

    /// <summary>
    /// Reported time moves only when advanced. Timers still run on real time (the base
    /// TimeProvider.CreateTimer), so a long deadline can never fire during the test.
    /// </summary>
    private sealed class ManualClock(DateTimeOffset start) : TimeProvider
    {
        private DateTimeOffset _now = start;
        public void Advance(TimeSpan by) => _now += by;
        public override DateTimeOffset GetUtcNow() => _now;
    }
    private sealed class Sink : IKrptRecoveryAuditSink
    {
        public List<KrptRecoveryAudit> Events { get; } = [];
        public Task PublishAsync(KrptRecoveryAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }
    private static ServiceProvider Services(Probe probe)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddHealthChecks().AddCheck("dependency", probe);
        return services.BuildServiceProvider();
    }

    private static (KrptDispatcher Dispatcher, KrptEnvelope Envelope) Dispatch(ServiceProvider services,
        KrptSystemRecoveryContext context, IKrptRecoveryAuditSink sink, TimeSpan? deadline = null,
        TimeProvider? clock = null)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var producer = new KrptSystemRecoveryAdapter(services.GetRequiredService<HealthCheckService>(), clock);
        // The staleness deadline is exercised deliberately below; here it only has to exceed the
        // wall-clock cost of two probes, which a loaded machine can push past a tight value.
        var handler = new KrptSystemRecoveryHandler(producer, context, sink,
            NullLogger<KrptSystemRecoveryHandler>.Instance, TimeSpan.FromMilliseconds(1),
            deadline ?? TimeSpan.FromSeconds(60), clock);
        return (new KrptDispatcher(registry, [handler]), KrptSystemRecoveryAdapter.CreateEnvelope(registry, context));
    }

    [Theory]
    [InlineData(HealthStatus.Degraded)]
    [InlineData(HealthStatus.Unhealthy)]
    public async Task Actual_host_probe_transition_is_observed_without_historical_or_restoration_claims(HealthStatus prior)
    {
        var probe = new Probe(prior, HealthStatus.Healthy);
        using var services = Services(probe);
        var sink = new Sink();
        var runtime = Dispatch(services, Context(), sink);
        var result = await runtime.Dispatcher.DispatchAsync(runtime.Envelope with { ExecutionMode = KrptExecutionMode.Validate });
        Assert.True(result.Executed);
        Assert.Equal(2, probe.Calls);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal("HOST_RECOVERY_OBSERVED", detail.RootElement.GetProperty("status").GetString());
        Assert.False(detail.RootElement.GetProperty("restorationVerified").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("historicalRecoveryVerified").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("recoveryExecuted").GetBoolean());
        Assert.DoesNotContain("sensitive-description", result.Detail);
        Assert.DoesNotContain("never-export", result.Detail);
        Assert.Equal("cause-08", Assert.Single(sink.Events).CausationId);
    }

    [Theory]
    [InlineData(HealthStatus.Healthy, HealthStatus.Healthy, "NO_PRIOR_DEGRADATION")]
    [InlineData(HealthStatus.Unhealthy, HealthStatus.Degraded, "RECOVERY_NOT_OBSERVED")]
    [InlineData(HealthStatus.Degraded, HealthStatus.Unhealthy, "RECOVERY_NOT_OBSERVED")]
    public async Task Nonrecovering_probe_results_do_not_claim_recovery(HealthStatus before, HealthStatus after, string status)
    {
        using var services = Services(new Probe(before, after));
        var runtime = Dispatch(services, Context(), new Sink());
        var result = await runtime.Dispatcher.DispatchAsync(runtime.Envelope with { ExecutionMode = KrptExecutionMode.Validate });
        Assert.False(result.Executed);
        Assert.Contains(status, result.Detail);
    }

    /// <summary>
    /// The staleness branch had no test: it was only ever reached by accident, when a loaded
    /// machine pushed two probes past the fixture's deadline and turned an unrelated assertion
    /// red. A real 2ms deadline still raced: its timeout token also cancels the observation
    /// delay, so a busy runner hit TIMED_OUT instead. Here the reported clock jumps past a long
    /// real deadline between the two observations, so the stale branch is reached every time.
    /// </summary>
    [Fact]
    public async Task An_observation_older_than_the_deadline_is_refused_as_stale()
    {
        var context = Context();
        var clock = new ManualClock(context.ReceivedAt);
        using var services = Services(new Probe(HealthStatus.Degraded, HealthStatus.Healthy)
        {
            OnCall = index => { if (index == 1) clock.Advance(TimeSpan.FromSeconds(40)); },
        });
        var runtime = Dispatch(services, context, new Sink(), TimeSpan.FromSeconds(30), clock);

        var result = await runtime.Dispatcher.DispatchAsync(
            runtime.Envelope with { ExecutionMode = KrptExecutionMode.Validate });

        Assert.False(result.Executed);
        Assert.Contains("INVALID_OR_STALE_TIME", result.Detail);
        // A stale window must not be reported as a recovery, which is the whole point of the branch.
        Assert.DoesNotContain("HOST_RECOVERY_OBSERVED", result.Detail);
    }

    [Fact]
    public async Task Canonical_observe_dispatch_does_not_silently_promote_mode()
    {
        var probe = new Probe(HealthStatus.Degraded, HealthStatus.Healthy);
        using var services = Services(probe);
        var sink = new Sink();
        var runtime = Dispatch(services, Context(), sink);
        Assert.Equal(KrptExecutionMode.Observe, runtime.Envelope.ExecutionMode);
        Assert.Equal(KrptRefusalReason.ObserveMode, (await runtime.Dispatcher.DispatchAsync(runtime.Envelope)).Refusal);
        Assert.Equal(0, probe.Calls);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("entity")]
    [InlineData("source")]
    [InlineData("event")]
    [InlineData("correlation")]
    [InlineData("cause")]
    [InlineData("evidence")]
    [InlineData("actor")]
    [InlineData("mode")]
    public async Task Context_mismatch_refuses_before_producer(string field)
    {
        var probe = new Probe(HealthStatus.Degraded, HealthStatus.Healthy);
        using var services = Services(probe);
        var sink = new Sink();
        var runtime = Dispatch(services, Context(), sink);
        var envelope = runtime.Envelope with { ExecutionMode = KrptExecutionMode.Validate };
        envelope = field switch
        {
            "tenant" => envelope with { OrganizationId = "other" },
            "entity" => envelope with { EntityId = "other" },
            "source" => envelope with { SourceSystem = "other" },
            "event" => envelope with { SourceEventId = "other" },
            "correlation" => envelope with { CorrelationId = "other" },
            "cause" => envelope with { CausationId = "other" },
            "evidence" => envelope with { EvidenceReferences = ["other"] },
            "actor" => envelope with { ActorId = "other" },
            _ => envelope with { ExecutionMode = KrptExecutionMode.LiveExecution },
        };
        Assert.False((await runtime.Dispatcher.DispatchAsync(envelope)).Executed);
        Assert.Equal(0, probe.Calls);
        Assert.Equal("correlation-08", Assert.Single(sink.Events).CorrelationId);
    }
}
