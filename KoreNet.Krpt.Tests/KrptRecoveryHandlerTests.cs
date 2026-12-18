using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRecoveryHandlerTests
{
    private static KrptEnvelope Envelope(bool reconcile = false) =>
        KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(
            reconcile ? KrptRecoveryReconcileHandler.Id : KrptRecoveryVerifyHandler.Id),
            reconcile ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate) with
        {
            OrganizationId = "private-tenant", EntityId = "private-entity", SourceSystem = "recovery-service",
            AuditClassification = "OPERATIONAL", DataClassification = "RESTRICTED",
            CausationId = "test-cause", EvidenceReferences = ["before-ref", "after-ref"],
            CreatedAt = DateTimeOffset.UtcNow.AddMinutes(-1),
        };

    private static KrptRecoveryEvidence Evidence(KrptEnvelope envelope) => new(
        envelope.KrptId, envelope.SourceSystem!, envelope.CreatedAt.AddMinutes(-2), envelope.CreatedAt.AddMinutes(-1),
        new(envelope.CorrelationId, envelope.CausationId, envelope.CreatedAt, envelope.OrganizationId!, envelope.EntityId!,
            new(new("backup-source", envelope.OrganizationId!, envelope.EntityId!, "before-ref"), true,
                [new("private/file.dat", 42, new string('a', 64))]),
            new(new("recovery-source", envelope.OrganizationId!, envelope.EntityId!, "after-ref"), true,
                [new("private/file.dat", 42, new string('a', 64))])));

    private static IKrptTriggerHandler Handler(KrptRecoveryEvidence evidence, Sink sink, bool reconcile = false) =>
        reconcile ? new KrptRecoveryReconcileHandler(evidence, sink, NullLogger<KrptRecoveryReconcileHandler>.Instance)
            : new KrptRecoveryVerifyHandler(evidence, sink, NullLogger<KrptRecoveryVerifyHandler>.Instance);

    private sealed class Sink : IKrptRecoveryAuditSink
    {
        public List<KrptRecoveryAudit> Events { get; } = [];
        public List<CancellationToken> Tokens { get; } = [];
        public Func<KrptRecoveryAudit, CancellationToken, Task>? OnPublish { get; init; }
        public Task PublishAsync(KrptRecoveryAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            Tokens.Add(ct);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private sealed class RecordingLogger<T> : ILogger<T>
    {
        public List<string> Entries { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
            Func<TState, Exception?, string> formatter)
        {
            Assert.Null(exception);
            Entries.Add(formatter(state, exception));
        }
    }

    public static IEnumerable<object[]> InvalidContexts()
    {
        foreach (var reconcile in new[] { false, true })
        foreach (var mutation in new[]
        {
            "trigger", "domain", "kind", "risk", "authorization", "boundary", "version", "krpt",
            "correlation", "causation", "idempotency", "tenant", "entity", "source", "reference",
            "duplicate-reference", "extra-reference", "null-references", "default-time", "offset-time", "future-time",
            "audit-classification", "data-classification",
        })
            yield return [reconcile, mutation];
    }

    [Theory]
    [MemberData(nameof(InvalidContexts))]
    public async Task Envelope_contract_mismatches_refuse(bool reconcile, string mutation)
    {
        var envelope = Envelope(reconcile);
        var evidence = Evidence(envelope);
        envelope = mutation switch
        {
            "trigger" => envelope with { TriggerId = "KRPT.DR.RESTORE" },
            "domain" => envelope with { Domain = "SYSTEM" },
            "kind" => envelope with { Kind = KrptKind.Command },
            "risk" => envelope with { Risk = KrptRisk.Medium },
            "authorization" => envelope with { Authorization = KrptAuthorization.Operator },
            "boundary" => envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            "version" => envelope with { Version = "2.0.0" },
            "audit-classification" => envelope with { AuditClassification = "FINANCIAL" },
            "data-classification" => envelope with { DataClassification = "PUBLIC" },
            "krpt" => envelope with { KrptId = "different" },
            "correlation" => envelope with { CorrelationId = "different" },
            "causation" => envelope with { CausationId = "different" },
            "idempotency" => envelope with { IdempotencyKey = "" },
            "tenant" => envelope with { OrganizationId = "different" },
            "entity" => envelope with { EntityId = "different" },
            "source" => envelope with { SourceSystem = "different" },
            "reference" => envelope with { EvidenceReferences = ["wrong", "after-ref"] },
            "duplicate-reference" => envelope with { EvidenceReferences = ["before-ref", "before-ref"] },
            "extra-reference" => envelope with { EvidenceReferences = ["before-ref", "after-ref", "extra"] },
            "null-references" => envelope with { EvidenceReferences = null! },
            "default-time" => envelope with { CreatedAt = default },
            "offset-time" => envelope with { CreatedAt = envelope.CreatedAt.ToOffset(TimeSpan.FromHours(1)) },
            "future-time" => envelope with { CreatedAt = DateTimeOffset.UtcNow.AddDays(1) },
            _ => throw new ArgumentException(nameof(mutation)),
        };
        var sink = new Sink();
        var result = await Handler(evidence, sink, reconcile).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.EndsWith(".failed", Assert.Single(sink.Events).EventType);
    }

    public static IEnumerable<object[]> InvalidEvidence()
    {
        foreach (var reconcile in new[] { false, true })
        foreach (var mutation in new[]
        {
            "null-request", "null-before", "null-source", "source-blank", "source-invalid", "source-oversized",
            "before-tenant", "after-tenant", "before-entity", "after-entity", "same-reference", "null-entries",
            "null-entry", "incomplete", "unknown-completeness", "duplicate-path", "absolute-path", "traversal",
            "hash", "uppercase-hash", "negative-size", "oversized", "default-before", "default-after",
            "offset-before", "offset-after", "reversed-captures", "future-capture", "evaluation", "evaluation-offset",
        })
            yield return [reconcile, mutation];
    }

    [Theory]
    [MemberData(nameof(InvalidEvidence))]
    public async Task Invalid_supplied_evidence_refuses_without_raw_values(bool reconcile, string mutation)
    {
        var envelope = Envelope(reconcile);
        var evidence = Evidence(envelope);
        var request = evidence.Comparison;
        var before = request.Before;
        var after = request.After;
        var entry = before.Entries[0];
        evidence = mutation switch
        {
            "default-before" => evidence with { BeforeCapturedAtUtc = default },
            "default-after" => evidence with { AfterCapturedAtUtc = default },
            "offset-before" => evidence with { BeforeCapturedAtUtc = evidence.BeforeCapturedAtUtc.ToOffset(TimeSpan.FromHours(1)) },
            "offset-after" => evidence with { AfterCapturedAtUtc = evidence.AfterCapturedAtUtc.ToOffset(TimeSpan.FromHours(1)) },
            "reversed-captures" => evidence with { BeforeCapturedAtUtc = envelope.CreatedAt },
            "future-capture" => evidence with { AfterCapturedAtUtc = envelope.CreatedAt.AddTicks(1) },
            _ => evidence with { Comparison = mutation switch
            {
                "null-request" => null!,
                "null-before" => request with { Before = null! },
                "evaluation" => request with { EvaluatedAtUtc = envelope.CreatedAt.AddTicks(-1) },
                "evaluation-offset" => request with { EvaluatedAtUtc = envelope.CreatedAt.ToOffset(TimeSpan.FromHours(1)) },
                "after-tenant" => request with { After = after with { Source = after.Source with { TenantId = "different" } } },
                "after-entity" => request with { After = after with { Source = after.Source with { EntityId = "different" } } },
                _ => request with { Before = mutation switch
                {
                    "null-source" => before with { Source = null! },
                    "source-blank" => before with { Source = before.Source with { SourceSystem = "" } },
                    "source-invalid" => before with { Source = before.Source with { SourceSystem = "private\nsource" } },
                    "source-oversized" => before with { Source = before.Source with { SourceSystem = new string('a', 129) } },
                    "before-tenant" => before with { Source = before.Source with { TenantId = "different" } },
                    "before-entity" => before with { Source = before.Source with { EntityId = "different" } },
                    "same-reference" => before with { Source = before.Source with { SnapshotReference = "after-ref" } },
                    "null-entries" => before with { Entries = null! },
                    "null-entry" => before with { Entries = [null!] },
                    "incomplete" => before with { Complete = false },
                    "unknown-completeness" => before with { Complete = null },
                    "duplicate-path" => before with { Entries = [entry, entry] },
                    "absolute-path" => before with { Entries = [entry with { RelativePath = "/private" }] },
                    "traversal" => before with { Entries = [entry with { RelativePath = "../private" }] },
                    "hash" => before with { Entries = [entry with { Sha256 = "private-digest" }] },
                    "uppercase-hash" => before with { Entries = [entry with { Sha256 = new string('A', 64) }] },
                    "negative-size" => before with { Entries = [entry with { SizeBytes = -1 }] },
                    "oversized" => before with { Entries = Enumerable.Repeat(entry, SuppliedRecoveryComparison.MaxEntries + 1).ToArray() },
                    _ => throw new ArgumentException(nameof(mutation)),
                } },
            } },
        };
        var sink = new Sink();
        var result = await Handler(evidence, sink, reconcile).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal("INVALID_EVIDENCE", result.Detail);
        Assert.DoesNotContain("private", JsonSerializer.Serialize(sink.Events));
        Assert.EndsWith(".failed", Assert.Single(sink.Events).EventType);
    }

    public static IEnumerable<object[]> UnsupportedModes()
    {
        foreach (var reconcile in new[] { false, true })
        foreach (var mode in Enum.GetValues<KrptExecutionMode>().Append((KrptExecutionMode)999))
            if (mode != (reconcile ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate))
                yield return [reconcile, mode];
    }

    [Theory]
    [MemberData(nameof(UnsupportedModes))]
    public async Task Only_declared_mode_is_supported(bool reconcile, KrptExecutionMode mode)
    {
        var envelope = Envelope(reconcile) with { ExecutionMode = mode };
        var sink = new Sink();
        var result = await Handler(Evidence(envelope), sink, reconcile).HandleAsync(envelope);
        Assert.False(result.Executed);
        Assert.Equal(mode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized,
            result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Canonical_dispatch_compares_without_trust_or_private_detail(bool reconcile)
    {
        var envelope = Envelope(reconcile);
        var evidence = Evidence(envelope);
        var sink = new Sink();
        var result = await new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [Handler(evidence, sink, reconcile)])
            .DispatchAsync(envelope);
        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(1, detail.RootElement.GetProperty("unchangedCount").GetInt32());
        foreach (var property in detail.RootElement.EnumerateObject().Where(property =>
            property.Name.EndsWith("Verified") || property.Name == "contextAuthenticated"))
            Assert.False(property.Value.GetBoolean());
        Assert.DoesNotContain("private", result.Detail);
        Assert.DoesNotContain("ref", result.Detail);
        Assert.DoesNotContain(new string('a', 64), result.Detail);
        Assert.DoesNotContain(envelope.KrptId, result.Detail);
        Assert.Equal("SUPPLIED_EQUAL", sink.Events[^1].Status);
        Assert.EndsWith(".completed", sink.Events[^1].EventType);
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(envelope.KrptId, audit.KrptId);
            Assert.Equal(envelope.TriggerId, audit.TriggerId);
            Assert.NotEqual(default, audit.TimestampUtc);
        });
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Differences_refuse_verification_but_reconciliation_runs_with_failed_audit(bool reconcile)
    {
        var envelope = Envelope(reconcile);
        var evidence = Evidence(envelope);
        evidence = evidence with { Comparison = evidence.Comparison with
        {
            Before = evidence.Comparison.Before with { Entries =
                [new("changed", 1, new string('a', 64)), new("missing", 1, new string('a', 64))] },
            After = evidence.Comparison.After with { Entries =
                [new("changed", 2, new string('a', 64)), new("extra", 1, new string('a', 64))] },
        } };
        var sink = new Sink();
        var result = await Handler(evidence, sink, reconcile).HandleAsync(envelope);
        Assert.Equal(reconcile, result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        foreach (var count in new[] { "missingCount", "extraCount", "changedCount" })
            Assert.Equal(1, detail.RootElement.GetProperty(count).GetInt32());
        Assert.Equal("SUPPLIED_DIVERGENCE", sink.Events[^1].Status);
        Assert.Equal("High", sink.Events[^1].Severity);
        Assert.EndsWith(".failed", sink.Events[^1].EventType);
        Assert.DoesNotContain(sink.Events, audit => audit.EventType.EndsWith(".completed"));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Empty_manifests_refuse(bool reconcile)
    {
        var envelope = Envelope(reconcile);
        var evidence = Evidence(envelope);
        evidence = evidence with { Comparison = evidence.Comparison with
        {
            Before = evidence.Comparison.Before with { Entries = [] },
            After = evidence.Comparison.After with { Entries = [] },
        } };
        var sink = new Sink();
        Assert.False((await Handler(evidence, sink, reconcile).HandleAsync(envelope)).Executed);
        Assert.Equal("INVALID_EVIDENCE", sink.Events[^1].Status);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task Sink_failures_never_return_success_or_leak_exceptions(int failedCall)
    {
        var envelope = Envelope();
        var calls = 0;
        var sink = new Sink { OnPublish = (_, _) => ++calls == failedCall
            ? throw new IOException("private/path/secret", new Exception("private digest")) : Task.CompletedTask };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => Handler(Evidence(envelope), sink).HandleAsync(envelope));
        Assert.DoesNotContain("private", error.ToString());
        Assert.Null(error.InnerException);
        Assert.Equal("RECOVERY_ERROR", sink.Events[^1].Status);
    }

    private sealed class ErrorThrowingLogger : ILogger<KrptRecoveryVerifyHandler>
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter)
        {
            if (logLevel == LogLevel.Error) throw new IOException("private-logger-secret");
        }
    }

    [Fact]
    public async Task Error_logger_failure_does_not_reclassify_caller_cancellation()
    {
        var envelope = Envelope();
        using var caller = new CancellationTokenSource();
        var sink = new Sink { OnPublish = (audit, _) =>
        {
            if (audit.Status != "CANCELLED") caller.Cancel();
            return Task.CompletedTask;
        } };
        var handler = new KrptRecoveryVerifyHandler(Evidence(envelope), sink, new ErrorThrowingLogger());
        var error = await Assert.ThrowsAsync<OperationCanceledException>(() => handler.HandleAsync(envelope, caller.Token));
        Assert.Equal(caller.Token, error.CancellationToken);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-logger-secret", error.ToString());
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
        Assert.DoesNotContain(sink.Events, audit => audit.Status == "RECOVERY_ERROR");
    }

    [Fact]
    public async Task Precancelled_request_still_audits_with_independent_token()
    {
        var envelope = Envelope();
        using var caller = new CancellationTokenSource();
        caller.Cancel();
        var sink = new Sink();
        var error = await Assert.ThrowsAsync<OperationCanceledException>(() =>
            Handler(Evidence(envelope), sink).HandleAsync(envelope, caller.Token));
        Assert.Equal(caller.Token, error.CancellationToken);
        Assert.Equal("CANCELLED", Assert.Single(sink.Events).Status);
        Assert.NotEqual(caller.Token, Assert.Single(sink.Tokens));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Cancellation_during_delivery_never_returns_success(bool failTerminalAudit)
    {
        var envelope = Envelope();
        using var caller = new CancellationTokenSource();
        var sink = new Sink { OnPublish = (audit, token) =>
        {
            if (audit.Status == "CANCELLED")
            {
                Assert.NotEqual(caller.Token, token);
                Assert.False(token.IsCancellationRequested);
                if (failTerminalAudit) throw new IOException("private cancellation failure");
            }
            else
            {
                caller.Cancel();
                throw new OperationCanceledException("private cancellation", new IOException("private inner"), caller.Token);
            }
            return Task.CompletedTask;
        } };
        var error = await Record.ExceptionAsync(() => Handler(Evidence(envelope), sink).HandleAsync(envelope, caller.Token));
        Assert.NotNull(error);
        if (failTerminalAudit) Assert.IsType<InvalidOperationException>(error);
        else Assert.Equal(caller.Token, Assert.IsType<OperationCanceledException>(error).CancellationToken);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private", error.ToString());
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
        Assert.DoesNotContain(sink.Events, audit => audit.EventType.EndsWith(".completed"));
    }

    [Fact]
    public async Task Uncooperative_terminal_sink_is_bounded_by_independent_five_second_deadline()
    {
        var envelope = Envelope();
        using var caller = new CancellationTokenSource();
        caller.Cancel();
        var pending = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new Sink { OnPublish = (_, _) => pending.Task };
        try
        {
            var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
                Handler(Evidence(envelope), sink).HandleAsync(envelope, caller.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal("Recovery terminal audit delivery failed.", error.Message);
            Assert.Null(error.InnerException);
            Assert.True(Assert.Single(sink.Tokens).IsCancellationRequested);
        }
        finally
        {
            pending.TrySetResult();
        }
    }

    [Fact]
    public async Task Required_logging_is_structured_redacted_and_does_not_report_success_after_sink_failure()
    {
        var envelope = Envelope();
        var logger = new RecordingLogger<KrptRecoveryVerifyHandler>();
        var sink = new Sink { OnPublish = (audit, _) => audit.EventType.EndsWith(".completed")
            ? throw new IOException("private error") : Task.CompletedTask };
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptRecoveryVerifyHandler(Evidence(envelope), sink, logger).HandleAsync(envelope));
        Assert.NotEmpty(logger.Entries);
        Assert.All(logger.Entries, line =>
        {
            using var audit = JsonDocument.Parse(line);
            Assert.Equal(envelope.CorrelationId, audit.RootElement.GetProperty("CorrelationId").GetString());
            Assert.Equal(envelope.CausationId, audit.RootElement.GetProperty("CausationId").GetString());
            Assert.DoesNotContain(".completed", audit.RootElement.GetProperty("EventType").GetString());
            Assert.DoesNotContain("private", line);
        });
        Assert.Contains(logger.Entries, line => line.Contains("AUDIT_DELIVERY_FAILED"));
    }

    [Fact]
    public async Task Snapshot_is_unchanged_by_audit_callbacks_and_does_not_mutate_input()
    {
        var envelope = Envelope();
        var evidence = Evidence(envelope);
        var entries = evidence.Comparison.After.Entries.ToList();
        evidence = evidence with { Comparison = evidence.Comparison with { After = evidence.Comparison.After with { Entries = entries } } };
        var sink = new Sink { OnPublish = (_, _) => { entries.Clear(); return Task.CompletedTask; } };
        var result = await Handler(evidence, sink).HandleAsync(envelope);
        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(1, detail.RootElement.GetProperty("afterCount").GetInt32());
        Assert.Single(evidence.Comparison.Before.Entries);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void All_constructor_dependencies_are_required(bool reconcile)
    {
        var evidence = Evidence(Envelope(reconcile));
        if (reconcile)
        {
            Assert.Throws<ArgumentNullException>(() => new KrptRecoveryReconcileHandler(null!, new Sink(), NullLogger<KrptRecoveryReconcileHandler>.Instance));
            Assert.Throws<ArgumentNullException>(() => new KrptRecoveryReconcileHandler(evidence, null!, NullLogger<KrptRecoveryReconcileHandler>.Instance));
            Assert.Throws<ArgumentNullException>(() => new KrptRecoveryReconcileHandler(evidence, new Sink(), null!));
        }
        else
        {
            Assert.Throws<ArgumentNullException>(() => new KrptRecoveryVerifyHandler(null!, new Sink(), NullLogger<KrptRecoveryVerifyHandler>.Instance));
            Assert.Throws<ArgumentNullException>(() => new KrptRecoveryVerifyHandler(evidence, null!, NullLogger<KrptRecoveryVerifyHandler>.Instance));
            Assert.Throws<ArgumentNullException>(() => new KrptRecoveryVerifyHandler(evidence, new Sink(), null!));
        }
    }
}