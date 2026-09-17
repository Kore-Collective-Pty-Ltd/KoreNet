using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptDuplicateEventHandlerTests
{
    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptDuplicateEventHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "tenant-a", EntityId = "entity-a", SourceSystem = "source-a", CausationId = "cause-a",
        AuditClassification = "SECURITY", DataClassification = "RESTRICTED",
        EvidenceReferences = ["evidence-a"], CreatedAt = DateTimeOffset.UtcNow,
    };

    private static KrptDuplicateEventEvidence Evidence(bool duplicate = true, bool conflict = false) => new(
        "tenant-a", "entity-a", "source-a", "evidence-a", DateTimeOffset.UtcNow.AddMinutes(-1),
        [new("tenant-a", "source-a", "private-event", new string('a', 64)),
         new("tenant-a", "source-a", duplicate ? "private-event" : "private-other", new string(conflict ? 'b' : 'a', 64))]);

    private sealed class Sink : IKrptDuplicateEventAuditSink
    {
        public List<KrptDuplicateEventAudit> Events { get; } = [];
        public Func<KrptDuplicateEventAudit, CancellationToken, Task>? Publish { get; init; }
        public Task PublishAsync(KrptDuplicateEventAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return Publish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    [Theory]
    [InlineData(true, false)]
    [InlineData(true, true)]
    [InlineData(false, false)]
    public async Task Computes_real_duplicate_assertion_and_redacts_identifiers(bool duplicate, bool conflict)
    {
        var sink = new Sink();
        var handler = new KrptDuplicateEventHandler(Evidence(duplicate, conflict), sink, NullLogger<KrptDuplicateEventHandler>.Instance);
        var result = await handler.HandleAsync(Envelope());
        Assert.Equal(duplicate, result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(duplicate, detail.RootElement.GetProperty("assertionSupported").GetBoolean());
        Assert.Equal(conflict ? 1 : 0, detail.RootElement.GetProperty("conflictingIdentityCount").GetInt32());
        Assert.False(detail.RootElement.GetProperty("payloadDigestVerified").GetBoolean());
        Assert.DoesNotContain("private", result.Detail!);
        Assert.Equal(duplicate ? "DUPLICATE_SUPPORTED" : "ASSERTION_NOT_SUPPORTED", sink.Events[^1].Status);
        Assert.All(sink.Events, record => Assert.DoesNotContain("private", JsonSerializer.Serialize(record)));
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("source")]
    [InlineData("empty")]
    [InlineData("digest")]
    [InlineData("time")]
    public async Task Invalid_evidence_refuses(string mutation)
    {
        var evidence = Evidence();
        evidence = mutation switch
        {
            "tenant" => evidence with { Observations = [evidence.Observations[0] with { TenantId = "other" }] },
            "source" => evidence with { Observations = [evidence.Observations[0] with { SourceId = "other" }] },
            "empty" => evidence with { Observations = [] },
            "digest" => evidence with { Observations = [evidence.Observations[0] with { Sha256Digest = "bad" }] },
            _ => evidence with { CapturedAtUtc = DateTimeOffset.UtcNow.AddDays(1) },
        };
        var sink = new Sink();
        var result = await new KrptDuplicateEventHandler(evidence, sink, NullLogger<KrptDuplicateEventHandler>.Instance).HandleAsync(Envelope());
        Assert.False(result.Executed);
        Assert.Equal("INVALID_EVIDENCE", Assert.Single(sink.Events).Status);
    }

    public static IEnumerable<object[]> UnsupportedModes() => Enum.GetValues<KrptExecutionMode>()
        .Where(mode => mode != KrptExecutionMode.Validate).Select(mode => new object[] { mode });

    [Theory]
    [MemberData(nameof(UnsupportedModes))]
    public async Task Non_validation_modes_never_run(KrptExecutionMode mode)
    {
        var sink = new Sink();
        var result = await new KrptDuplicateEventHandler(Evidence(), sink, NullLogger<KrptDuplicateEventHandler>.Instance)
            .HandleAsync(Envelope() with { ExecutionMode = mode });
        Assert.False(result.Executed);
        Assert.Equal(mode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
    }

    [Theory]
    [InlineData("trigger")]
    [InlineData("kind")]
    [InlineData("domain")]
    [InlineData("risk")]
    [InlineData("authorization")]
    [InlineData("boundary")]
    [InlineData("version")]
    [InlineData("audit")]
    [InlineData("data")]
    [InlineData("correlation")]
    [InlineData("causation")]
    [InlineData("idempotency")]
    public async Task Canonical_context_mismatches_refuse(string mutation)
    {
        var envelope = Envelope();
        envelope = mutation switch
        {
            "trigger" => envelope with { TriggerId = "KRPT.SECURITY.REPLAY_DETECTED" },
            "kind" => envelope with { Kind = KrptKind.Command },
            "domain" => envelope with { Domain = "SYSTEM" },
            "risk" => envelope with { Risk = KrptRisk.Low },
            "authorization" => envelope with { Authorization = KrptAuthorization.Operator },
            "boundary" => envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            "version" => envelope with { Version = "2.0.0" },
            "audit" => envelope with { AuditClassification = "OPERATIONAL" },
            "data" => envelope with { DataClassification = "PUBLIC" },
            "correlation" => envelope with { CorrelationId = "private\nsecret" },
            "causation" => envelope with { CausationId = "private\nsecret" },
            _ => envelope with { IdempotencyKey = "" },
        };
        var sink = new Sink();
        var result = await new KrptDuplicateEventHandler(Evidence(), sink, NullLogger<KrptDuplicateEventHandler>.Instance).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal("INVALID_ENVELOPE", Assert.Single(sink.Events).Status);
        Assert.DoesNotContain("private", JsonSerializer.Serialize(sink.Events));
    }

    [Theory]
    [InlineData(10000, true)]
    [InlineData(10001, false)]
    public async Task Observation_limit_is_enforced(int count, bool allowed)
    {
        var evidence = Evidence();
        evidence = evidence with { Observations = Enumerable.Repeat(evidence.Observations[0], count).ToArray() };
        var sink = new Sink();
        var result = await new KrptDuplicateEventHandler(evidence, sink, NullLogger<KrptDuplicateEventHandler>.Instance).HandleAsync(Envelope());
        Assert.Equal(allowed, result.Executed);
        if (!allowed) Assert.Equal("INVALID_EVIDENCE", Assert.Single(sink.Events).Status);
    }

    [Fact]
    public async Task Snapshot_is_isolated_from_audit_callback_mutation_and_digest_case_is_ignored()
    {
        var evidence = Evidence();
        var observations = evidence.Observations.ToList();
        observations[1] = observations[1] with { Sha256Digest = new string('A', 64) };
        evidence = evidence with { Observations = observations };
        var sink = new Sink { Publish = (_, _) => { observations.Clear(); return Task.CompletedTask; } };
        var result = await new KrptDuplicateEventHandler(evidence, sink, NullLogger<KrptDuplicateEventHandler>.Instance).HandleAsync(Envelope());
        Assert.True(result.Executed);
        using var details = JsonDocument.Parse(result.Detail!);
        Assert.Equal(2, details.RootElement.GetProperty("observationCount").GetInt32());
        Assert.Equal(1, details.RootElement.GetProperty("repeatObservationCount").GetInt32());
        Assert.Equal(0, details.RootElement.GetProperty("conflictingIdentityCount").GetInt32());
    }

    private sealed class BrokenLogger : ILogger<KrptDuplicateEventHandler>
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter) => throw new IOException("private-logger");
    }

    [Fact]
    public async Task Logger_failure_still_publishes_failure_without_success()
    {
        var sink = new Sink();
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptDuplicateEventHandler(Evidence(), sink, new BrokenLogger()).HandleAsync(Envelope()));
        Assert.DoesNotContain("private", error.ToString());
        Assert.Equal("LOGGING_FAILED", Assert.Single(sink.Events).Status);
        Assert.Null(error.InnerException);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Cancellation_terminal_failure_is_bounded_and_sanitized(bool stalled)
    {
        using var caller = new CancellationTokenSource();
        caller.Cancel();
        var pending = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new Sink { Publish = (_, token) =>
        {
            Assert.NotEqual(caller.Token, token);
            return stalled ? pending.Task : Task.FromException(new IOException("private-transport"));
        } };
        try
        {
            var error = await Record.ExceptionAsync(() => new KrptDuplicateEventHandler(Evidence(), sink,
                NullLogger<KrptDuplicateEventHandler>.Instance).HandleAsync(Envelope(), caller.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.NotNull(error);
            if (stalled) Assert.Equal(caller.Token, Assert.IsType<OperationCanceledException>(error).CancellationToken);
            else Assert.IsType<InvalidOperationException>(error);
            Assert.DoesNotContain("private", error.ToString());
            Assert.Null(error.InnerException);
            Assert.Equal("CANCELLED", Assert.Single(sink.Events).Status);
        }
        finally { pending.TrySetResult(); }
    }

    [Fact]
    public async Task Audit_failure_is_sanitized()
    {
        var sink = new Sink { Publish = (_, _) => throw new IOException("private-secret") };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptDuplicateEventHandler(Evidence(), sink, NullLogger<KrptDuplicateEventHandler>.Instance).HandleAsync(Envelope()));
        Assert.DoesNotContain("private", error.ToString());
        Assert.Null(error.InnerException);
    }

    [Fact]
    public async Task Cancellation_after_publication_has_independent_terminal_audit()
    {
        using var caller = new CancellationTokenSource();
        var sink = new Sink { Publish = (record, token) =>
        {
            if (record.Status == "CANCELLED") Assert.NotEqual(caller.Token, token);
            else caller.Cancel();
            return Task.CompletedTask;
        } };
        var error = await Assert.ThrowsAsync<OperationCanceledException>(() =>
            new KrptDuplicateEventHandler(Evidence(), sink, NullLogger<KrptDuplicateEventHandler>.Instance).HandleAsync(Envelope(), caller.Token));
        Assert.Equal(caller.Token, error.CancellationToken);
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
    }
}