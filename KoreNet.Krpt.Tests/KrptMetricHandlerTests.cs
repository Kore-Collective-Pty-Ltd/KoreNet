using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptMetricHandlerTests
{
    private static readonly DateTimeOffset Timestamp = new(2026, 9, 1, 0, 0, 0, TimeSpan.Zero);
    private static KrptMetricEvidence Evidence() => new("tenant", "entity", "source", "evidence", "queue.depth", "items",
        [new(Timestamp, long.MaxValue), new(Timestamp.AddSeconds(1), long.MaxValue)]);
    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptMetricHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "tenant", EntityId = "entity", SourceSystem = "source", CausationId = "cause",
        AuditClassification = "OPERATIONAL", DataClassification = "INTERNAL", EvidenceReferences = ["evidence"],
        CreatedAt = Timestamp.AddMinutes(1),
    };
    private sealed class Sink : IKrptMetricAuditSink
    {
        public List<KrptMetricAudit> Events { get; } = [];
        public Func<KrptMetricAudit, CancellationToken, Task>? Publish { get; init; }
        public Task PublishAsync(KrptMetricAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return Publish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    [Fact]
    public async Task Records_snapshot_and_exact_total_without_overflow()
    {
        var sink = new Sink();
        var result = await new KrptMetricHandler(Evidence(), sink).HandleAsync(Envelope());
        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal("18446744073709551614", detail.RootElement.GetProperty("total").GetString());
        Assert.False(detail.RootElement.GetProperty("sourceAuthenticityVerified").GetBoolean());
        Assert.Equal(Evidence().Samples, sink.Events[^1].Metric!.Samples);
        Assert.Null(sink.Events[0].Metric);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("source")]
    [InlineData("unit")]
    [InlineData("empty")]
    [InlineData("duplicate")]
    [InlineData("future")]
    [InlineData("oversized")]
    public async Task Invalid_evidence_refuses_without_recording_samples(string field)
    {
        var evidence = Evidence();
        evidence = field switch
        {
            "tenant" => evidence with { OrganizationId = "other" },
            "source" => evidence with { SourceSystem = "other" },
            "unit" => evidence with { Unit = "bad\nunit" },
            "empty" => evidence with { Samples = [] },
            "duplicate" => evidence with { Samples = [new(Timestamp, 0), new(Timestamp, 1)] },
            "future" => evidence with { Samples = [new(Envelope().CreatedAt.AddTicks(1), 0)] },
            _ => evidence with { Samples = Enumerable.Repeat(new KrptMetricSample(Timestamp, 0), 10001).ToArray() },
        };
        var sink = new Sink();
        Assert.False((await new KrptMetricHandler(evidence, sink).HandleAsync(Envelope())).Executed);
        Assert.Null(Assert.Single(sink.Events).Metric);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.Reconcile)]
    public async Task Unsupported_mode_never_records(KrptExecutionMode mode)
    {
        var sink = new Sink();
        Assert.False((await new KrptMetricHandler(Evidence(), sink).HandleAsync(Envelope() with { ExecutionMode = mode })).Executed);
        Assert.Null(Assert.Single(sink.Events).Metric);
    }

    [Theory]
    [InlineData("started")]
    [InlineData("completed")]
    public async Task Sink_failure_is_sanitized_and_prevents_success(string phase)
    {
        var sink = new Sink { Publish = (audit, _) => audit.EventType.EndsWith(phase)
            ? Task.FromException(new IOException("private-secret")) : Task.CompletedTask };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => new KrptMetricHandler(Evidence(), sink).HandleAsync(Envelope()));
        Assert.DoesNotContain("private-secret", error.ToString());
        Assert.Null(error.InnerException);
    }

    [Fact]
    public async Task Copies_samples_before_audit_callbacks()
    {
        var samples = Evidence().Samples.ToList();
        var sink = new Sink { Publish = (_, _) => { samples.Clear(); return Task.CompletedTask; } };
        Assert.True((await new KrptMetricHandler(Evidence() with { Samples = samples }, sink).HandleAsync(Envelope())).Executed);
        Assert.Equal(2, sink.Events[^1].Metric!.Samples.Count);
    }

    [Fact]
    public async Task Completion_cancellation_audits_independently_and_never_returns_success()
    {
        using var caller = new CancellationTokenSource();
        var sink = new Sink { Publish = (audit, token) =>
        {
            if (audit.EventType.EndsWith("completed")) caller.Cancel();
            if (audit.Status == "CANCELLED") Assert.False(token.IsCancellationRequested);
            return Task.CompletedTask;
        } };
        var error = await Assert.ThrowsAsync<OperationCanceledException>(() =>
            new KrptMetricHandler(Evidence(), sink).HandleAsync(Envelope(), caller.Token));
        Assert.Equal(caller.Token, error.CancellationToken);
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
    }

    [Fact]
    public async Task Chain_root_can_omit_causation()
    {
        var sink = new Sink();
        Assert.True((await new KrptMetricHandler(Evidence(), sink).HandleAsync(Envelope() with { CausationId = null })).Executed);
        Assert.All(sink.Events, audit => Assert.Null(audit.CausationId));
    }

    private sealed class ThrowingSamples : IReadOnlyList<KrptMetricSample>
    {
        public int Count => 1;
        public KrptMetricSample this[int index] => throw new IOException("private-secret");
        public IEnumerator<KrptMetricSample> GetEnumerator() => throw new IOException("private-secret");
        System.Collections.IEnumerator System.Collections.IEnumerable.GetEnumerator() => GetEnumerator();
    }

    [Fact]
    public async Task Failed_sample_enumeration_is_audited_without_private_exception()
    {
        var sink = new Sink();
        var result = await new KrptMetricHandler(Evidence() with { Samples = new ThrowingSamples() }, sink).HandleAsync(Envelope());
        Assert.False(result.Executed);
        Assert.Equal("INVALID_EVIDENCE", result.Detail);
        Assert.Null(Assert.Single(sink.Events).Metric);
    }

    public static IEnumerable<object[]> CorruptMetadata()
    {
        string[] fields = ["TriggerId", "Domain", "Version", "AuditClassification", "DataClassification",
            "KrptId", "CorrelationId", "CausationId", "IdempotencyKey", "OrganizationId", "EntityId", "SourceSystem"];
        foreach (var field in fields)
        foreach (var value in new string?[] { null, "", "bad\nmetadata", new('a', 129) })
            if (field != "CausationId" || value is not null) yield return [field, value!];
        foreach (var field in new[] { "Kind", "Risk", "Authorization", "Boundary" })
            yield return [field, "other"];
    }

    [Theory]
    [MemberData(nameof(CorruptMetadata))]
    public async Task T01_Corrupt_metadata_refuses_without_metric(string field, string? value)
    {
        var envelope = Envelope();
        envelope = field switch
        {
            "TriggerId" => envelope with { TriggerId = value! },
            "Domain" => envelope with { Domain = value! },
            "Version" => envelope with { Version = value! },
            "AuditClassification" => envelope with { AuditClassification = value },
            "DataClassification" => envelope with { DataClassification = value },
            "KrptId" => envelope with { KrptId = value! },
            "CorrelationId" => envelope with { CorrelationId = value! },
            "CausationId" => envelope with { CausationId = value },
            "IdempotencyKey" => envelope with { IdempotencyKey = value! },
            "OrganizationId" => envelope with { OrganizationId = value },
            "EntityId" => envelope with { EntityId = value },
            "SourceSystem" => envelope with { SourceSystem = value },
            "Kind" => envelope with { Kind = KrptKind.Command },
            "Risk" => envelope with { Risk = KrptRisk.High },
            "Authorization" => envelope with { Authorization = KrptAuthorization.None },
            "Boundary" => envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            _ => throw new ArgumentOutOfRangeException(nameof(field)),
        };
        var sink = new Sink();
        Assert.False((await new KrptMetricHandler(Evidence(), sink).HandleAsync(envelope)).Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("krpt.metric.refused", audit.EventType);
        Assert.Equal(field is "OrganizationId" or "EntityId" or "SourceSystem" ? "INVALID_EVIDENCE" : "INVALID_ENVELOPE", audit.Status);
        Assert.Equal(KrptMetricHandler.Id, audit.TriggerId);
        Assert.Equal(field == "CorrelationId" ? "invalid" : envelope.CorrelationId, audit.CorrelationId);
        Assert.Equal(field == "CausationId" ? null : envelope.CausationId, audit.CausationId);
        Assert.Null(audit.Metric);
    }

    [Theory]
    [InlineData("null-evidence")]
    [InlineData("empty-evidence")]
    [InlineData("null-reference")]
    [InlineData("wrong-case")]
    [InlineData("duplicate-reference")]
    [InlineData("extra-reference")]
    [InlineData("null-policy")]
    [InlineData("policy")]
    [InlineData("blank-policy")]
    public async Task T02_References_require_exact_single_evidence_and_empty_policy(string scenario)
    {
        var envelope = Envelope();
        envelope = scenario switch
        {
            "null-evidence" => envelope with { EvidenceReferences = null! },
            "empty-evidence" => envelope with { EvidenceReferences = [] },
            "null-reference" => envelope with { EvidenceReferences = [null!] },
            "wrong-case" => envelope with { EvidenceReferences = ["Evidence"] },
            "duplicate-reference" => envelope with { EvidenceReferences = ["evidence", "evidence"] },
            "extra-reference" => envelope with { EvidenceReferences = ["evidence", "other"] },
            "null-policy" => envelope with { PolicyReferences = null! },
            "policy" => envelope with { PolicyReferences = ["policy"] },
            "blank-policy" => envelope with { PolicyReferences = [""] },
            _ => throw new ArgumentOutOfRangeException(nameof(scenario)),
        };
        var sink = new Sink();
        Assert.False((await new KrptMetricHandler(Evidence(), sink).HandleAsync(envelope)).Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("INVALID_EVIDENCE", audit.Status);
        Assert.Null(audit.Metric);
    }

    public static IEnumerable<object[]> MetricTokens()
    {
        foreach (var field in new[] { "name", "unit" })
        {
            foreach (var value in new string?[] { null, "", " ", " leading", "trailing ", ".leading", "bad\nvalue", "bad\0value", "bad\tvalue", "m\u00e9tric", new('a', 129) })
                yield return [field, value!, false];
            foreach (var value in new[] { "0", "queue.depth-items_total:count", new string('a', 128) })
                yield return [field, value, true];
        }
    }

    [Theory]
    [MemberData(nameof(MetricTokens))]
    public async Task T03_Name_and_unit_enforce_token_grammar_and_bounds(string field, string? value, bool accepted)
    {
        var evidence = field == "name" ? Evidence() with { Name = value! } : Evidence() with { Unit = value! };
        var sink = new Sink();
        Assert.Equal(accepted, (await new KrptMetricHandler(evidence, sink).HandleAsync(Envelope())).Executed);
        if (accepted)
        {
            Assert.Equal("SUPPLIED_METRIC_RECORDED", sink.Events[^1].Status);
            Assert.Equal(value, field == "name" ? sink.Events[^1].Metric!.Name : sink.Events[^1].Metric!.Unit);
        }
        else
        {
            Assert.Equal("INVALID_EVIDENCE", Assert.Single(sink.Events).Status);
            Assert.Null(sink.Events[0].Metric);
        }
    }

    [Theory]
    [InlineData("null-samples", false)]
    [InlineData("null-sample", false)]
    [InlineData("default-sample-time", false)]
    [InlineData("offset-sample-time", false)]
    [InlineData("future-sample-time", false)]
    [InlineData("default-evaluation-time", false)]
    [InlineData("offset-evaluation-time", false)]
    [InlineData("future-evaluation-time", false)]
    [InlineData("equal-evaluation-time", true)]
    public async Task T04_Samples_require_present_UTC_times_not_after_evaluation(string scenario, bool accepted)
    {
        var envelope = Envelope();
        var evidence = Evidence();
        switch (scenario)
        {
            case "null-samples": evidence = evidence with { Samples = null! }; break;
            case "null-sample": evidence = evidence with { Samples = [null!] }; break;
            case "default-sample-time": evidence = evidence with { Samples = [new(default, 0)] }; break;
            case "offset-sample-time": evidence = evidence with { Samples = [new(Timestamp.ToOffset(TimeSpan.FromHours(2)), 0)] }; break;
            case "future-sample-time": evidence = evidence with { Samples = [new(envelope.CreatedAt.AddTicks(1), 0)] }; break;
            case "default-evaluation-time": envelope = envelope with { CreatedAt = default }; break;
            case "offset-evaluation-time": envelope = envelope with { CreatedAt = envelope.CreatedAt.ToOffset(TimeSpan.FromHours(-2)) }; break;
            case "future-evaluation-time": envelope = envelope with { CreatedAt = DateTimeOffset.MaxValue }; break;
            case "equal-evaluation-time": evidence = evidence with { Samples = [new(envelope.CreatedAt, 0)] }; break;
            default: throw new ArgumentOutOfRangeException(nameof(scenario));
        }
        var sink = new Sink();
        Assert.Equal(accepted, (await new KrptMetricHandler(evidence, sink).HandleAsync(envelope)).Executed);
        if (accepted) Assert.Equal(envelope.CreatedAt, Assert.Single(sink.Events[^1].Metric!.Samples).TimestampUtc);
        else Assert.Null(Assert.Single(sink.Events).Metric);
    }

    [Theory]
    [InlineData(0, 1, 2, true)]
    [InlineData(0, 0, 1, false)]
    [InlineData(0, 1, 1, false)]
    [InlineData(2, 1, 0, false)]
    [InlineData(0, 2, 1, false)]
    public async Task T05_Ordering_is_strict_and_does_not_sort_or_deduplicate(int first, int second, int third, bool accepted)
    {
        KrptMetricSample[] samples = [new(Timestamp.AddTicks(first), 1), new(Timestamp.AddTicks(second), 2), new(Timestamp.AddTicks(third), 3)];
        var original = samples.ToArray();
        var sink = new Sink();
        Assert.Equal(accepted, (await new KrptMetricHandler(Evidence() with { Samples = samples }, sink).HandleAsync(Envelope())).Executed);
        Assert.Equal(original, samples);
        if (accepted) Assert.Equal(original, sink.Events[^1].Metric!.Samples);
        else Assert.Null(Assert.Single(sink.Events).Metric);
    }

    [Theory]
    [InlineData(-7L, -3L, "-10", -7L, -3L)]
    [InlineData(0L, 0L, "0", 0L, 0L)]
    [InlineData(long.MinValue, long.MinValue, "-18446744073709551616", long.MinValue, long.MinValue)]
    [InlineData(long.MinValue, long.MaxValue, "-1", long.MinValue, long.MaxValue)]
    [InlineData(long.MinValue, 0L, "-9223372036854775808", long.MinValue, 0L)]
    [InlineData(-7L, 7L, "0", -7L, 7L)]
    public async Task T06_Signed_totals_are_exact_without_clamping(long first, long second, string total, long minimum, long maximum)
    {
        var sink = new Sink();
        var evidence = Evidence() with { Samples = [new(Timestamp, first), new(Timestamp.AddTicks(1), second)] };
        var result = await new KrptMetricHandler(evidence, sink).HandleAsync(Envelope());
        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal("supplied-integer-metric-batch", detail.RootElement.GetProperty("scope").GetString());
        Assert.Equal(2, detail.RootElement.GetProperty("count").GetInt32());
        Assert.Equal(total, detail.RootElement.GetProperty("total").GetString());
        Assert.Equal(minimum, detail.RootElement.GetProperty("minimum").GetInt64());
        Assert.Equal(maximum, detail.RootElement.GetProperty("maximum").GetInt64());
        foreach (var property in new[] { "sourceAuthenticityVerified", "sourceCompletenessVerified", "persistentDeduplicationVerified" })
            Assert.False(detail.RootElement.GetProperty(property).GetBoolean());
        Assert.Equal(evidence.Samples, sink.Events[^1].Metric!.Samples);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task T07_Pre_cancel_precedes_validation_and_audits_independently(bool invalidEvidence)
    {
        using var caller = new CancellationTokenSource();
        caller.Cancel();
        var sink = new Sink { Publish = (_, token) =>
        {
            Assert.True(token.CanBeCanceled);
            Assert.False(token.IsCancellationRequested);
            Assert.NotEqual(caller.Token, token);
            return Task.CompletedTask;
        } };
        var evidence = invalidEvidence ? Evidence() with { Samples = [] } : Evidence();
        var error = await Assert.ThrowsAsync<OperationCanceledException>(() => new KrptMetricHandler(evidence, sink).HandleAsync(Envelope(), caller.Token));
        Assert.Equal(caller.Token, error.CancellationToken);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("krpt.metric.cancelled", audit.EventType);
        Assert.Equal("CANCELLED", audit.Status);
        Assert.Null(audit.Metric);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task T08_Cancel_while_started_sink_pending_never_completes(bool cooperativeSink)
    {
        using var caller = new CancellationTokenSource();
        var started = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new Sink { Publish = (audit, token) =>
        {
            if (audit.EventType == "krpt.metric.started")
            {
                started.TrySetResult(true);
                return cooperativeSink ? pending.Task.WaitAsync(token) : pending.Task;
            }
            Assert.Equal("CANCELLED", audit.Status);
            Assert.False(token.IsCancellationRequested);
            return Task.CompletedTask;
        } };
        var operation = new KrptMetricHandler(Evidence(), sink).HandleAsync(Envelope(), caller.Token);
        try
        {
            await started.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            Assert.False(operation.IsCompleted);
            caller.Cancel();
            var error = await Assert.ThrowsAsync<OperationCanceledException>(() => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(caller.Token, error.CancellationToken);
            Assert.Equal(new[] { "krpt.metric.started", "krpt.metric.cancelled" }, sink.Events.Select(audit => audit.EventType));
            Assert.All(sink.Events, audit => Assert.Null(audit.Metric));
        }
        finally
        {
            pending.TrySetResult(true);
        }
    }

    [Theory]
    [InlineData("refused", false)]
    [InlineData("refused", true)]
    [InlineData("completed", false)]
    [InlineData("completed", true)]
    [InlineData("cancelled", false)]
    [InlineData("cancelled", true)]
    public async Task T09_Terminal_delivery_failure_is_sanitized_including_foreign_cancellation(string phase, bool sinkCancellation)
    {
        using var caller = new CancellationTokenSource();
        if (phase == "cancelled") caller.Cancel();
        var sink = new Sink { Publish = (audit, _) => audit.EventType == "krpt.metric." + phase
            ? Task.FromException(sinkCancellation ? new OperationCanceledException("private-secret") : new IOException("private-secret"))
            : Task.CompletedTask };
        var evidence = phase == "refused" ? Evidence() with { Samples = [] } : Evidence();
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => new KrptMetricHandler(evidence, sink).HandleAsync(Envelope(), caller.Token));
        Assert.Equal(phase == "cancelled" ? "Metric cancellation audit failed." : "Metric audit delivery failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-secret", error.ToString());
        Assert.Equal("krpt.metric." + phase, sink.Events[^1].EventType);
        Assert.Equal(phase == "completed" ? 2 : 1, sink.Events.Count);
        if (phase != "completed") Assert.Null(sink.Events[^1].Metric);
    }

    [Theory]
    [InlineData(1, true)]
    [InlineData(KrptMetricHandler.MaxSamples, true)]
    [InlineData(KrptMetricHandler.MaxSamples + 1, false)]
    public async Task T10_Sample_limit_is_inclusive_and_audit_snapshot_is_immutable(int count, bool accepted)
    {
        var samples = Enumerable.Range(0, count).Select(index => new KrptMetricSample(Timestamp.AddTicks(index), index)).ToList();
        var original = samples.ToArray();
        var sink = new Sink { Publish = (audit, _) =>
        {
            if (audit.EventType == "krpt.metric.started")
            {
                samples[0] = new(Timestamp, long.MinValue);
                samples.Clear();
            }
            if (audit.Metric is not null)
            {
                var published = Assert.IsAssignableFrom<IList<KrptMetricSample>>(audit.Metric.Samples);
                Assert.True(published.IsReadOnly);
                Assert.Throws<NotSupportedException>(() => published[0] = new(Timestamp, -1));
                Assert.Throws<NotSupportedException>(() => published.Clear());
            }
            return Task.CompletedTask;
        } };
        var result = await new KrptMetricHandler(Evidence() with { Samples = samples }, sink).HandleAsync(Envelope());
        Assert.Equal(accepted, result.Executed);
        if (accepted)
        {
            Assert.Empty(samples);
            Assert.Equal(original, sink.Events[^1].Metric!.Samples);
            using var detail = JsonDocument.Parse(result.Detail!);
            Assert.Equal(count, detail.RootElement.GetProperty("count").GetInt32());
            Assert.Equal(count == 1 ? "0" : "49995000", detail.RootElement.GetProperty("total").GetString());
        }
        else
        {
            Assert.Equal(original, samples);
            Assert.Equal("INVALID_EVIDENCE", Assert.Single(sink.Events).Status);
            Assert.Null(sink.Events[0].Metric);
        }
    }
}