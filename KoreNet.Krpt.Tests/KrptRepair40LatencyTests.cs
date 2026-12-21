using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40LatencyTests
{
    private static readonly DateTimeOffset Start = new(2026, 9, 1, 0, 0, 0, TimeSpan.Zero);
    private static readonly DateTimeOffset End = Start.AddDays(1);

    private sealed class AuditSink : IKrptLatencyBreachAuditSink
    {
        public List<KrptLatencyBreachAudit> Events { get; } = [];
        public List<CancellationToken> Tokens { get; } = [];
        public Func<KrptLatencyBreachAudit, CancellationToken, Task>? OnPublish { get; init; }
        public Task PublishAsync(KrptLatencyBreachAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            Tokens.Add(ct);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private sealed class RecordingLogger : ILogger<KrptLatencyBreachHandler>
    {
        public List<string> Messages { get; } = [];
        public Action? OnLog { get; init; }
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
            Func<TState, Exception?, string> formatter)
        {
            OnLog?.Invoke();
            Messages.Add(formatter(state, exception));
        }
    }

    private static KrptLatencyBreachEvidence Evidence() => new(
        new("policy:1", "metrics", "org", "service", "latency", 95, 100, Start, End),
        new("observation:1", "metrics", "org", "service", "latency", [200, 0, 100], Start, End, End, true));

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptLatencyBreachHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "org", EntityId = "service", SourceSystem = "metrics", CreatedAt = End,
        EvidenceReferences = ["observation:1"], PolicyReferences = ["policy:1"],
        Boundary = KrptBoundary.InternalTruth, CausationId = "source-event",
    };

    private static KrptLatencyBreachHandler Handler(KrptLatencyBreachEvidence evidence, AuditSink sink) =>
        new(evidence, sink, NullLogger<KrptLatencyBreachHandler>.Instance);

    [Theory]
    [InlineData(1, 0, 0, 1, false)]
    [InlineData(33, 0, 0, 1, false)]
    [InlineData(34, 99, 100, 2, true)]
    [InlineData(50, 100, 100, 2, false)]
    [InlineData(67, 100, 200, 3, true)]
    [InlineData(95, 200, 200, 3, false)]
    [InlineData(100, 199, 200, 3, true)]
    public async Task Nearest_rank_is_exact_and_breach_is_strict(int percentile, long threshold,
        long expected, int rank, bool breached)
    {
        var evidence = Evidence();
        evidence = evidence with { Policy = evidence.Policy with { Percentile = percentile, ThresholdMicroseconds = threshold } };
        var original = evidence.Observation.SamplesMicroseconds!.ToArray();
        var sink = new AuditSink();
        var envelope = Envelope();
        var result = await new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [Handler(evidence, sink)])
            .DispatchAsync(envelope);
        Assert.Equal(breached, result.Executed);
        using var json = JsonDocument.Parse(result.Detail!);
        Assert.Equal(expected, json.RootElement.GetProperty("observedMicroseconds").GetInt64());
        Assert.Equal(rank, json.RootElement.GetProperty("nearestRank").GetInt32());
        Assert.Equal(breached, json.RootElement.GetProperty("assertionSupported").GetBoolean());
        Assert.Equal(original, evidence.Observation.SamplesMicroseconds);
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal(result.Detail, sink.Events[^1].Detail);
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(envelope.KrptId, audit.KrptId);
            Assert.Equal(KrptLatencyBreachHandler.Id, audit.TriggerId);
            Assert.Equal(TimeSpan.Zero, audit.TimestampUtc.Offset);
        });
    }

    [Fact]
    public async Task Every_percentile_matches_independent_decimal_ceiling_rank()
    {
        long[] samples = [9, 1, 9, 5, 3, 9, 0];
        for (var percentile = 1; percentile <= 100; percentile++)
        {
            var evidence = Evidence();
            var rank = (int)decimal.Ceiling(percentile / 100m * samples.Length);
            evidence = evidence with
            {
                Policy = evidence.Policy with { Percentile = percentile, ThresholdMicroseconds = 5 },
                Observation = evidence.Observation with { SamplesMicroseconds = samples },
            };
            var result = await Handler(evidence, new AuditSink()).HandleAsync(Envelope());
            using var json = JsonDocument.Parse(result.Detail!);
            Assert.Equal(samples.Order().ElementAt(rank - 1), json.RootElement.GetProperty("observedMicroseconds").GetInt64());
            Assert.Equal(rank, json.RootElement.GetProperty("nearestRank").GetInt32());
        }
    }

    [Theory]
    [InlineData(1, 1, long.MaxValue - 1, true)]
    [InlineData(10000, 100, long.MaxValue, false)]
    [InlineData(10000, 1, long.MaxValue - 1, true)]
    public async Task Singleton_ties_and_maximum_longs_do_not_overflow(int count, int percentile,
        long threshold, bool breached)
    {
        var evidence = Evidence();
        evidence = evidence with
        {
            Policy = evidence.Policy with { Percentile = percentile, ThresholdMicroseconds = threshold },
            Observation = evidence.Observation with { SamplesMicroseconds = Enumerable.Repeat(long.MaxValue, count).ToArray() },
        };
        var result = await Handler(evidence, new AuditSink()).HandleAsync(Envelope());
        Assert.Equal(breached, result.Executed);
        using var json = JsonDocument.Parse(result.Detail!);
        Assert.Equal(long.MaxValue, json.RootElement.GetProperty("observedMicroseconds").GetInt64());
        Assert.Equal(count, json.RootElement.GetProperty("sampleCount").GetInt32());
    }

    [Theory]
    [InlineData(1, 100, 99)]
    [InlineData(50, 5000, 4999)]
    [InlineData(99, 9900, 9899)]
    [InlineData(100, 10000, 9999)]
    public async Task Maximum_sample_count_selects_exact_rank_from_distinct_values(
        int percentile, int expectedRank, long expectedObserved)
    {
        var evidence = Evidence();
        var samples = Enumerable.Range(0, 10000).Reverse().Select(value => (long)value).ToArray();
        var original = samples.ToArray();
        evidence = evidence with
        {
            Policy = evidence.Policy with { Percentile = percentile, ThresholdMicroseconds = expectedObserved - 1 },
            Observation = evidence.Observation with { SamplesMicroseconds = samples },
        };
        var result = await Handler(evidence, new AuditSink()).HandleAsync(Envelope());
        Assert.True(result.Executed);
        using var json = JsonDocument.Parse(result.Detail!);
        Assert.Equal(10000, json.RootElement.GetProperty("sampleCount").GetInt32());
        Assert.Equal(expectedRank, json.RootElement.GetProperty("nearestRank").GetInt32());
        Assert.Equal(expectedObserved, json.RootElement.GetProperty("observedMicroseconds").GetInt64());
        Assert.Equal(original, samples);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    [InlineData(2)]
    public async Task Capture_between_window_end_and_evaluation_is_inclusive(long captureTicks)
    {
        var evidence = Evidence();
        evidence = evidence with { Observation = evidence.Observation with { CapturedAtUtc = End.AddTicks(captureTicks) } };
        var sink = new AuditSink();
        var result = await Handler(evidence, sink).HandleAsync(Envelope() with { CreatedAt = End.AddTicks(2) });
        Assert.True(result.Executed);
        Assert.Equal(new[] { "krpt.latency.started", "krpt.latency.completed" },
            sink.Events.Select(audit => audit.EventType));
    }

    [Theory]
    [InlineData("Metrics", "policy")]
    [InlineData("Metrics", "observation")]
    [InlineData("Metrics", "both")]
    [InlineData(" metrics", "both")]
    [InlineData("metrics ", "both")]
    public async Task Source_binding_is_ordinal_without_trimming(string source, string changedRecord)
    {
        var evidence = Evidence();
        evidence = evidence with
        {
            Policy = evidence.Policy with { SourceSystem = changedRecord == "observation" ? "metrics" : source },
            Observation = evidence.Observation with { SourceSystem = changedRecord == "policy" ? "metrics" : source },
        };
        var sink = new AuditSink();
        var result = await Handler(evidence, sink).HandleAsync(Envelope());
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("krpt.latency.refused", audit.EventType);
        Assert.Equal("INVALID_EVIDENCE", audit.Status);
        Assert.Null(audit.Detail);
    }

    [Fact]
    public async Task Invalid_policy_samples_and_complete_window_are_refused()
    {
        var evidence = Evidence();
        var policy = evidence.Policy;
        var observation = evidence.Observation;
        KrptLatencyBreachEvidence[] invalid =
        [
            evidence with { Policy = null! }, evidence with { Observation = null! },
            evidence with { Policy = policy with { Percentile = null } },
            evidence with { Policy = policy with { Percentile = 0 } },
            evidence with { Policy = policy with { Percentile = 101 } },
            evidence with { Policy = policy with { Percentile = int.MaxValue } },
            evidence with { Policy = policy with { ThresholdMicroseconds = null } },
            evidence with { Policy = policy with { ThresholdMicroseconds = -1 } },
            evidence with { Observation = observation with { SamplesMicroseconds = null } },
            evidence with { Observation = observation with { SamplesMicroseconds = [] } },
            evidence with { Observation = observation with { SamplesMicroseconds = new long[10001] } },
            evidence with { Observation = observation with { SamplesMicroseconds = [0, -1] } },
            evidence with { Observation = observation with { SamplesMicroseconds = [long.MinValue] } },
            evidence with { Observation = observation with { CompleteWindow = null } },
            evidence with { Observation = observation with { CompleteWindow = false } },
            evidence with { Policy = policy with { WindowStartUtc = default } },
            evidence with { Policy = policy with { WindowStartUtc = End } },
            evidence with { Policy = policy with { WindowStartUtc = End.AddTicks(1) } },
            evidence with { Policy = policy with { WindowEndUtc = default } },
            evidence with { Policy = policy with { WindowStartUtc = Start.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Policy = policy with { WindowEndUtc = End.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Observation = observation with { WindowStartUtc = Start.AddTicks(1) } },
            evidence with { Observation = observation with { WindowEndUtc = End.AddTicks(1) } },
            evidence with { Observation = observation with { WindowEndUtc = End.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Observation = observation with { WindowStartUtc = Start.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Observation = observation with { CapturedAtUtc = default } },
            evidence with { Observation = observation with { CapturedAtUtc = End.AddTicks(-1) } },
            evidence with { Observation = observation with { CapturedAtUtc = End.AddTicks(1) } },
            evidence with { Observation = observation with { CapturedAtUtc = End.ToOffset(TimeSpan.FromHours(1)) } },
        ];
        foreach (var item in invalid)
        {
            var sink = new AuditSink();
            var result = await Handler(item, sink).HandleAsync(Envelope());
            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.Null(Assert.Single(sink.Events).Detail);
        }
    }

    [Fact]
    public async Task Evidence_must_match_tenant_entity_source_metric_and_references()
    {
        var evidence = Evidence();
        var policy = evidence.Policy;
        var observation = evidence.Observation;
        KrptLatencyBreachEvidence[] invalid =
        [
            evidence with { Policy = policy with { OrganizationId = "other" } },
            evidence with { Observation = observation with { OrganizationId = "other" } },
            evidence with { Policy = policy with { EntityId = "other" } },
            evidence with { Observation = observation with { EntityId = "other" } },
            evidence with { Policy = policy with { SourceSystem = "other" } },
            evidence with { Observation = observation with { SourceSystem = "other" } },
            evidence with { Policy = policy with { MetricName = "" } },
            evidence with { Observation = observation with { MetricName = "other" } },
            evidence with { Policy = policy with { EvidenceReference = "other" } },
            evidence with { Observation = observation with { EvidenceReference = "policy:1" } },
            evidence with { Policy = policy with { MetricName = new string('x', 513) } },
            evidence with { Policy = policy with { MetricName = "\ud800" } },
        ];
        foreach (var item in invalid)
            Assert.False((await Handler(item, new AuditSink()).HandleAsync(Envelope())).Executed);

        var envelope = Envelope();
        KrptEnvelope[] invalidEnvelopes =
        [
            envelope with { OrganizationId = null }, envelope with { EntityId = " " },
            envelope with { SourceSystem = "other" }, envelope with { SourceSystem = null },
            envelope with { PolicyReferences = null! }, envelope with { EvidenceReferences = null! },
            envelope with { PolicyReferences = [] }, envelope with { EvidenceReferences = [] },
            envelope with { EvidenceReferences = ["observation:1", "observation:1"] },
            envelope with { PolicyReferences = ["policy:1", "policy:1"] },
            envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            envelope with { Boundary = (KrptBoundary)999 }, envelope with { CreatedAt = default },
            envelope with { CreatedAt = End.ToOffset(TimeSpan.FromHours(1)) },
            envelope with { TriggerId = "other" }, envelope with { Domain = "other" },
            envelope with { Kind = KrptKind.Command }, envelope with { Risk = KrptRisk.High },
            envelope with { Authorization = KrptAuthorization.None }, envelope with { Version = "other" },
            envelope with { CorrelationId = "" }, envelope with { KrptId = "" },
            envelope with { IdempotencyKey = "" }, envelope with { CausationId = "\n" },
        ];
        foreach (var item in invalidEnvelopes)
            Assert.False((await Handler(evidence, new AuditSink()).HandleAsync(item)).Executed);
    }

    [Fact]
    public async Task Result_audit_and_logs_are_aggregate_only_and_make_no_trust_claim()
    {
        const string privateLabel = "sensitive-source-label";
        var evidence = Evidence();
        evidence = evidence with
        {
            Policy = evidence.Policy with { SourceSystem = privateLabel, MetricName = privateLabel, EvidenceReference = privateLabel + "-policy" },
            Observation = evidence.Observation with { SourceSystem = privateLabel, MetricName = privateLabel, EvidenceReference = privateLabel + "-observation" },
        };
        var envelope = Envelope() with
        {
            SourceSystem = privateLabel, PolicyReferences = [evidence.Policy.EvidenceReference],
            EvidenceReferences = [evidence.Observation.EvidenceReference],
        };
        var sink = new AuditSink();
        var logger = new RecordingLogger();
        var result = await new KrptLatencyBreachHandler(evidence, sink, logger).HandleAsync(envelope);
        Assert.True(result.Executed);
        Assert.DoesNotContain(privateLabel, JsonSerializer.Serialize(result));
        Assert.DoesNotContain(privateLabel, JsonSerializer.Serialize(sink.Events));
        Assert.All(logger.Messages, message => Assert.DoesNotContain(privateLabel, message));
        using var json = JsonDocument.Parse(result.Detail!);
        foreach (var flag in new[] { "sourceAuthenticityVerified", "adoptedPolicyVerified", "windowCompletenessVerified" })
            Assert.False(json.RootElement.GetProperty(flag).GetBoolean());
        Assert.False(json.RootElement.TryGetProperty("samplesMicroseconds", out _));
    }

    [Fact]
    public async Task Samples_are_copied_before_audit_await_and_never_sorted_in_place()
    {
        long[] samples = [200, 0, 100];
        var evidence = Evidence();
        evidence = evidence with { Observation = evidence.Observation with { SamplesMicroseconds = samples } };
        var sink = new AuditSink
        {
            OnPublish = (audit, _) =>
            {
                if (audit.EventType == "krpt.latency.started") Array.Fill(samples, 0L);
                return Task.CompletedTask;
            },
        };
        Assert.True((await Handler(evidence, sink).HandleAsync(Envelope())).Executed);
    }

    [Fact]
    public async Task Nonvalidate_modes_refuse_and_catalog_observe_default_is_unchanged()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        Assert.Equal(KrptExecutionMode.Observe, registry.Get(KrptLatencyBreachHandler.Id).Mode);
        foreach (var mode in Enum.GetValues<KrptExecutionMode>().Append((KrptExecutionMode)999))
        {
            if (mode == KrptExecutionMode.Validate) continue;
            var result = await Handler(Evidence(), new AuditSink()).HandleAsync(Envelope() with { ExecutionMode = mode });
            Assert.False(result.Executed);
        }
        var sink = new AuditSink();
        var dispatcher = new KrptDispatcher(registry, [Handler(Evidence(), sink)]);
        var observed = await dispatcher.DispatchAsync(Envelope() with { ExecutionMode = KrptExecutionMode.Observe });
        Assert.Equal(KrptRefusalReason.ObserveMode, observed.Refusal);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData("before")]
    [InlineData("started")]
    [InlineData("completed")]
    [InlineData("failed")]
    [InlineData("refused")]
    public async Task Cancellation_uses_independent_terminal_audit_token(string stage)
    {
        using var cancellation = new CancellationTokenSource();
        var evidence = Evidence();
        if (stage == "failed")
            evidence = evidence with { Policy = evidence.Policy with { ThresholdMicroseconds = 200 } };
        if (stage == "refused")
            evidence = evidence with { Observation = evidence.Observation with { CompleteWindow = false } };
        CancellationToken terminalToken = default;
        var sink = new AuditSink
        {
            OnPublish = (audit, token) =>
            {
                if (audit.EventType == "krpt.latency." + stage) cancellation.Cancel();
                if (audit.EventType == "krpt.latency.cancelled")
                {
                    terminalToken = token;
                    Assert.True(token.CanBeCanceled);
                    Assert.False(token.IsCancellationRequested);
                    Assert.NotEqual(cancellation.Token, token);
                }
                return Task.CompletedTask;
            },
        };
        if (stage == "before") cancellation.Cancel();
        var exception = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Handler(evidence, sink).HandleAsync(Envelope(), cancellation.Token));
        Assert.Equal(cancellation.Token, exception.CancellationToken);
        var expectedEvents = stage switch
        {
            "before" => new[] { "krpt.latency.cancelled" },
            "started" => new[] { "krpt.latency.started", "krpt.latency.cancelled" },
            "refused" => new[] { "krpt.latency.refused", "krpt.latency.cancelled" },
            _ => new[] { "krpt.latency.started", "krpt.latency." + stage, "krpt.latency.cancelled" },
        };
        Assert.Equal(expectedEvents, sink.Events.Select(audit => audit.EventType));
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
        Assert.Null(sink.Events[^1].Detail);
        Assert.True(terminalToken.CanBeCanceled);
    }

    [Fact]
    public async Task Cancellation_audit_is_bounded_even_when_sink_ignores_its_token()
    {
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink { OnPublish = (_, _) => pending.Task };
        var callerToken = new CancellationToken(true);
        var operation = Handler(Evidence(), sink).HandleAsync(Envelope(), callerToken);
        try
        {
            var failure = await Assert.ThrowsAsync<OperationCanceledException>(() => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(callerToken, failure.CancellationToken);
            Assert.Null(failure.InnerException);
            Assert.NotEqual(callerToken, Assert.Single(sink.Tokens));
            Assert.True(sink.Tokens[0].IsCancellationRequested);
        }
        finally
        {
            pending.TrySetResult(true);
        }
    }

    [Theory]
    [InlineData("started")]
    [InlineData("completed")]
    public async Task Audit_failure_prevents_success_and_redacts_exception(string stage)
    {
        var sink = new AuditSink
        {
            OnPublish = (audit, _) => audit.EventType == "krpt.latency." + stage
                ? Task.FromException(new IOException("secret-transport-detail", new Exception("private-inner"))) : Task.CompletedTask,
        };
        var exception = await Assert.ThrowsAsync<InvalidOperationException>(() => Handler(Evidence(), sink).HandleAsync(Envelope()));
        Assert.DoesNotContain("secret-transport-detail", exception.ToString());
        Assert.Null(exception.InnerException);
        Assert.Equal("VALIDATION_OR_AUDIT_FAILED", sink.Events[^1].Status);
        Assert.Null(sink.Events[^1].Detail);
    }

    [Theory]
    [InlineData(1, false)]
    [InlineData(2, false)]
    [InlineData(1, true)]
    public async Task Logger_failure_attempts_redacted_failure_audit_and_never_returns_success(int failOnCall, bool sinkFails)
    {
        var calls = 0;
        var logger = new RecordingLogger
        {
            OnLog = () =>
            {
                if (++calls >= failOnCall) throw new IOException("private-logger", new Exception("private-inner"));
            },
        };
        var sink = new AuditSink
        {
            OnPublish = (_, _) => sinkFails
                ? Task.FromException(new IOException("private-sink", new Exception("private-inner")))
                : Task.CompletedTask,
        };
        var envelope = Envelope();
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptLatencyBreachHandler(Evidence(), sink, logger).HandleAsync(envelope));
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Messages));
        Assert.Equal(failOnCall + 1, sink.Events.Count);
        Assert.All(sink.Events.Skip(failOnCall - 1), failure =>
        {
            Assert.Equal("krpt.latency.failed", failure.EventType);
            Assert.Equal("LOGGING_FAILED", failure.Status);
            Assert.Null(failure.Detail);
            Assert.Equal(envelope.CorrelationId, failure.CorrelationId);
            Assert.Equal(envelope.CausationId, failure.CausationId);
        });
        Assert.DoesNotContain(sink.Events, audit => audit.Status == "BREACH_SUPPORTED");
    }

    [Theory]
    [InlineData("krpt.latency.started")]
    [InlineData("krpt.latency.completed")]
    public async Task Uncooperative_normal_sink_is_bounded_by_caller_cancellation(string eventType)
    {
        using var caller = new CancellationTokenSource();
        var entered = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink
        {
            OnPublish = (audit, _) =>
            {
                if (audit.EventType != eventType) return Task.CompletedTask;
                entered.TrySetResult(true);
                return pending.Task;
            },
        };
        var operation = Handler(Evidence(), sink).HandleAsync(Envelope(), caller.Token);
        try
        {
            await entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            caller.Cancel();
            var error = await Assert.ThrowsAsync<OperationCanceledException>(() => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(caller.Token, error.CancellationToken);
            Assert.Null(error.InnerException);
            Assert.False(pending.Task.IsCompleted);
            Assert.Equal("CANCELLED", sink.Events[^1].Status);
            Assert.NotEqual(caller.Token, sink.Tokens[^1]);
            Assert.True(sink.Tokens[^1].CanBeCanceled);
            Assert.False(sink.Tokens[^1].IsCancellationRequested);
        }
        finally
        {
            pending.TrySetResult(true);
        }
    }

    [Fact]
    public async Task Null_dependencies_and_envelope_fail_explicitly()
    {
        var logger = NullLogger<KrptLatencyBreachHandler>.Instance;
        Assert.Throws<ArgumentNullException>(() => new KrptLatencyBreachHandler(null!, new AuditSink(), logger));
        Assert.Throws<ArgumentNullException>(() => new KrptLatencyBreachHandler(Evidence(), null!, logger));
        Assert.Throws<ArgumentNullException>(() => new KrptLatencyBreachHandler(Evidence(), new AuditSink(), null!));
        await Assert.ThrowsAsync<ArgumentNullException>(() => Handler(Evidence(), new AuditSink()).HandleAsync(null!));
    }
}