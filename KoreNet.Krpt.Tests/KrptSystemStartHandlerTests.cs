using KoreNet.Common.Krpt;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemStartHandlerTests
{
    [Fact]
    public void Registration_rejects_missing_identity_duplicate_and_execution_mode()
    {
        var services = new ServiceCollection();
        Assert.Throws<ArgumentException>(() => services.AddKrptSystemStart(new("", "service", "instance")));
        Assert.Throws<ArgumentException>(() => services.AddKrptSystemStart(
            new("tenant", "service", "instance", KrptExecutionMode.LiveExecution)));
        services.AddKrptSystemStart(new("tenant", "service", "instance"));
        Assert.Throws<InvalidOperationException>(() => services.AddKrptSystemStart(new("tenant", "service", "instance")));
    }

    [Fact]
    public async Task Old_process_evidence_is_rejected_by_new_process()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        using var oldLifetime = new Lifetime();
        using var oldProducer = new KrptSystemStartProducer(oldLifetime, registry, "tenant", "service", "old-instance");
        oldLifetime.Started.Cancel();
        using var newLifetime = new Lifetime();
        using var newProducer = new KrptSystemStartProducer(newLifetime, registry, "tenant", "service", "new-instance");
        newLifetime.Started.Cancel();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry,
            [new KrptSystemStartHandler(newProducer, sink, NullLogger<KrptSystemStartHandler>.Instance)]);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, (await dispatcher.DispatchAsync(
            oldProducer.Observation! with { ExecutionMode = KrptExecutionMode.Validate })).Refusal);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task Cancellation_before_dispatch_does_not_publish_or_consume_observation()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        using var lifetime = new Lifetime();
        using var producer = new KrptSystemStartProducer(lifetime, registry, "tenant", "service", "instance");
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry,
            [new KrptSystemStartHandler(producer, sink, NullLogger<KrptSystemStartHandler>.Instance)]);
        lifetime.Started.Cancel();
        var envelope = producer.Observation! with { ExecutionMode = KrptExecutionMode.Validate };
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => dispatcher.DispatchAsync(envelope, ct: new CancellationToken(true)));
        Assert.Empty(sink.Events);
        Assert.True((await dispatcher.DispatchAsync(envelope)).Executed);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("source")]
    [InlineData("entity")]
    [InlineData("event")]
    [InlineData("timestamp")]
    [InlineData("evidence")]
    [InlineData("authorization")]
    [InlineData("version")]
    public async Task Caller_mutation_cannot_claim_host_evidence(string field)
    {
        using var lifetime = new Lifetime();
        var registry = KrptConformanceTests.LoadRegistry();
        using var producer = new KrptSystemStartProducer(lifetime, registry, "tenant", "service", "instance");
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry,
            [new KrptSystemStartHandler(producer, sink, NullLogger<KrptSystemStartHandler>.Instance)]);
        lifetime.Started.Cancel();
        var envelope = producer.Observation! with { ExecutionMode = KrptExecutionMode.Validate };
        envelope = field switch
        {
            "tenant" => envelope with { OrganizationId = "other" },
            "source" => envelope with { SourceSystem = "other" },
            "entity" => envelope with { EntityId = "other" },
            "event" => envelope with { SourceEventId = "other" },
            "timestamp" => envelope with { CreatedAt = envelope.CreatedAt.AddSeconds(-1) },
            "evidence" => envelope with { EvidenceReferences = [] },
            "authorization" => envelope with { Authorization = KrptAuthorization.None },
            "version" => envelope with { Version = "2.0.0" },
            _ => throw new ArgumentOutOfRangeException(nameof(field)),
        };
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, (await dispatcher.DispatchAsync(envelope)).Refusal);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task Concurrent_duplicates_publish_once_and_return_same_result()
    {
        using var lifetime = new Lifetime();
        var registry = KrptConformanceTests.LoadRegistry();
        using var producer = new KrptSystemStartProducer(lifetime, registry, "tenant", "service", "instance");
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry,
            [new KrptSystemStartHandler(producer, sink, NullLogger<KrptSystemStartHandler>.Instance)]);
        lifetime.Started.Cancel();
        var envelope = producer.Observation! with { ExecutionMode = KrptExecutionMode.Validate };
        var results = await Task.WhenAll(Enumerable.Range(0, 16).Select(_ => dispatcher.DispatchAsync(envelope)));
        Assert.All(results, result => Assert.Same(results[0], result));
        Assert.Single(sink.Events);
        Assert.Contains("\"ReadinessAssessed\":null", results[0].Detail);
        Assert.Contains("\"ServiceStartExecuted\":false", results[0].Detail);
    }

    private sealed class AmbiguousSink : IKrptSystemStartAuditSink
    {
        public List<KrptSystemStartAudit> Attempts { get; } = [];
        public Task PublishAsync(KrptSystemStartAudit audit, CancellationToken ct)
        {
            Attempts.Add(audit);
            return audit.EventType.EndsWith(".failed", StringComparison.Ordinal)
                ? Task.CompletedTask : Task.FromException(new IOException("sensitive transport detail"));
        }
    }

    [Fact]
    public async Task Ambiguous_audit_routes_redacted_failure_and_prevents_blind_replay()
    {
        using var lifetime = new Lifetime();
        var registry = KrptConformanceTests.LoadRegistry();
        using var producer = new KrptSystemStartProducer(lifetime, registry, "tenant", "service", "instance");
        var sink = new AmbiguousSink();
        var dispatcher = new KrptDispatcher(registry,
            [new KrptSystemStartHandler(producer, sink, NullLogger<KrptSystemStartHandler>.Instance)]);
        lifetime.Started.Cancel();
        var envelope = producer.Observation! with { ExecutionMode = KrptExecutionMode.Validate };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => dispatcher.DispatchAsync(envelope));
        Assert.DoesNotContain("sensitive", error.Message);
        Assert.Equal("AUDIT_ACCEPTANCE_UNKNOWN", sink.Attempts[1].Status);
        Assert.Equal(envelope.CorrelationId, sink.Attempts[1].CorrelationId);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, (await dispatcher.DispatchAsync(envelope)).Refusal);
        Assert.Equal(2, sink.Attempts.Count);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe, false, "OBSERVE_ONLY")]
    [InlineData(KrptExecutionMode.Validate, true, "HOST_STARTED_OBSERVED")]
    public async Task Real_host_start_reaches_dispatch_and_audit(KrptExecutionMode mode, bool executed, string status)
    {
        var sink = new Sink();
        using var host = new HostBuilder().ConfigureServices(services =>
        {
            services.AddLogging();
            services.AddSingleton(KrptConformanceTests.LoadRegistry());
            services.AddSingleton<IKrptSystemStartAuditSink>(sink);
            services.AddKrptSystemStart(new("test-tenant", "test-service", "test-instance", mode));
        }).Build();
        var adapter = host.Services.GetRequiredService<KrptSystemStartAdapter>();
        var producer = host.Services.GetRequiredService<KrptSystemStartProducer>();
        Assert.Null(producer.Observation);
        await host.StartAsync();
        await adapter.ExecuteTask!.WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.Equal(executed, adapter.LastResult!.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal(status, audit.Status);
        Assert.Equal(producer.Observation!.SourceEventId, audit.SourceEventId);
        Assert.Equal(producer.Observation.CorrelationId, audit.CorrelationId);
        Assert.Equal(KrptExecutionMode.Observe, producer.Observation.ExecutionMode);
        await host.StopAsync();
        Assert.False(producer.IsCurrent);
    }

    private sealed class Sink : IKrptSystemStartAuditSink
    {
        public List<KrptSystemStartAudit> Events { get; } = [];
        public Task PublishAsync(KrptSystemStartAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    private sealed class Lifetime : IHostApplicationLifetime, IDisposable
    {
        public CancellationTokenSource Started { get; } = new();
        public CancellationTokenSource Stopping { get; } = new();
        public CancellationTokenSource Stopped { get; } = new();
        public CancellationToken ApplicationStarted => Started.Token;
        public CancellationToken ApplicationStopping => Stopping.Token;
        public CancellationToken ApplicationStopped => Stopped.Token;
        public void StopApplication() => Stopping.Cancel();
        public void Dispose() { Started.Dispose(); Stopping.Dispose(); Stopped.Dispose(); }
    }

    [Fact]
    public async Task Lifecycle_signal_is_required_and_observe_mode_is_preserved()
    {
        using var lifetime = new Lifetime();
        var registry = KrptConformanceTests.LoadRegistry();
        using var producer = new KrptSystemStartProducer(lifetime, registry, "test-tenant", "test-service", "test-instance");
        var sink = new Sink();
        var handler = new KrptSystemStartHandler(producer, sink, NullLogger<KrptSystemStartHandler>.Instance);
        var dispatcher = new KrptDispatcher(registry, [handler]);
        Assert.Null(producer.Observation);
        var unbound = KrptConformanceTests.EnvelopeFor(registry.Get(handler.TriggerId), KrptExecutionMode.Validate);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, (await dispatcher.DispatchAsync(unbound)).Refusal);
        lifetime.Started.Cancel();
        var observation = Assert.IsType<KrptEnvelope>(producer.Observation);
        Assert.Equal(KrptExecutionMode.Observe, observation.ExecutionMode);
        Assert.Equal(KrptRefusalReason.ObserveMode, (await dispatcher.DispatchAsync(observation)).Refusal);
        Assert.Empty(sink.Events);
        Assert.True((await dispatcher.DispatchAsync(observation with { ExecutionMode = KrptExecutionMode.Validate })).Executed);
        Assert.Equal("HOST_STARTED_OBSERVED", Assert.Single(sink.Events).Status);
        lifetime.StopApplication();
        Assert.Equal(KrptRefusalReason.EvidenceMismatch,
            (await dispatcher.DispatchAsync(observation with { ExecutionMode = KrptExecutionMode.Validate })).Refusal);
    }
}