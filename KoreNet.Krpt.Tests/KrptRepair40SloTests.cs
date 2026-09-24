using System.Globalization;
using System.Numerics;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40SloTests
{
    private static readonly DateTimeOffset Start = new(2026, 9, 1, 0, 0, 0, TimeSpan.Zero);
    private static readonly DateTimeOffset End = Start.AddDays(1);

    private sealed class AuditSink(Func<KrptSloBreachAudit, CancellationToken, Task> publish)
        : IKrptSloBreachAuditSink
    {
        public List<KrptSloBreachAudit> Attempts { get; } = [];
        public List<CancellationToken> Tokens { get; } = [];
        public List<KrptSloBreachAudit> Delivered { get; } = [];

        public async Task PublishAsync(KrptSloBreachAudit audit, CancellationToken ct)
        {
            Attempts.Add(audit);
            Tokens.Add(ct);
            ct.ThrowIfCancellationRequested();
            await publish(audit, ct);
            Delivered.Add(audit);
        }
    }

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptSloBreachHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "org", EntityId = "service", CreatedAt = End,
        EvidenceReferences = ["observation:1"], PolicyReferences = ["policy:1"],
        Boundary = KrptBoundary.InternalTruth, CausationId = "source-event",
    };

    private static KrptSloBreachHandler Handler(AuditSink sink, long badEvents = 2,
        ILogger<KrptSloBreachHandler>? logger = null) => new(
        new KrptSloBreachEvidence(
            new("policy:1", "policy-store", "org", "service", "availability", "requests",
                0.99m, Start, End),
            new("observation:1", "metrics-store", "org", "service", "availability", "requests",
                100, badEvents, Start, End, End, true)),
        sink, logger ?? NullLogger<KrptSloBreachHandler>.Instance);

    private sealed class ThrowingLogger(int failOnCall) : ILogger<KrptSloBreachHandler>
    {
        private int _calls;
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter)
        {
            if (++_calls == failOnCall)
                throw new InvalidOperationException("private-logger", new IOException("private-inner"));
        }
    }

    [Theory]
    [InlineData(1, false)]
    [InlineData(2, false)]
    [InlineData(1, true)]
    public async Task Logger_failure_attempts_redacted_failure_audit_and_never_returns_success(int failOnCall, bool sinkFails)
    {
        var sink = new AuditSink((audit, _) => sinkFails
            ? Task.FromException(new IOException("private-sink", new Exception("private-inner")))
            : Task.CompletedTask);
        var envelope = Envelope();

        var error = await Record.ExceptionAsync(() =>
            Handler(sink, logger: new ThrowingLogger(failOnCall)).HandleAsync(envelope));

        Assert.NotNull(error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + JsonSerializer.Serialize(sink.Attempts));
        Assert.Equal(failOnCall, sink.Attempts.Count);
        var failure = sink.Attempts.Last();
        Assert.Equal("krpt.slo.failed", failure.EventType);
        Assert.Equal("LOGGING_FAILED", failure.Status);
        Assert.Null(failure.Detail);
        Assert.Equal(envelope.CorrelationId, failure.CorrelationId);
        Assert.Equal(envelope.CausationId, failure.CausationId);
        Assert.DoesNotContain(sink.Delivered, audit => audit.Status == "BREACH_SUPPORTED");
    }

    [Fact]
    public async Task Maxscale_objective_with_long_counts_at_exact_threshold_is_not_a_breach()
    {
        const long totalEvents = long.MaxValue - 1;
        const long badEvents = totalEvents / 2;
        var sink = new AuditSink((audit, token) => Task.CompletedTask);
        var envelope = Envelope();
        var handler = new KrptSloBreachHandler(
            new KrptSloBreachEvidence(
                new("policy:1", "policy-store", "org", "service", "availability", "requests",
                    0.5000000000000000000000000000m, Start, End),
                new("observation:1", "metrics-store", "org", "service", "availability", "requests",
                    totalEvents, badEvents, Start, End, End, true)),
            sink, NullLogger<KrptSloBreachHandler>.Instance);

        var result = await handler.HandleAsync(envelope).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        using var document = JsonDocument.Parse(result.Detail!);
        var detail = document.RootElement;
        Assert.False(detail.GetProperty("breached").GetBoolean());
        Assert.False(detail.GetProperty("assertionSupported").GetBoolean());
        Assert.True(detail.GetProperty("compliant").GetBoolean());
        Assert.Equal(totalEvents, detail.GetProperty("totalEvents").GetInt64());
        Assert.Equal(badEvents, detail.GetProperty("badEvents").GetInt64());
        var denominator = BigInteger.Pow(10, 28);
        Assert.Equal((denominator / 2).ToString(CultureInfo.InvariantCulture),
            detail.GetProperty("objectiveNumerator").GetString());
        Assert.Equal(denominator.ToString(CultureInfo.InvariantCulture),
            detail.GetProperty("objectiveDenominator").GetString());
        Assert.Equal((badEvents * denominator).ToString(CultureInfo.InvariantCulture),
            detail.GetProperty("allowedBadNumerator").GetString());
        Assert.Equal(denominator.ToString(CultureInfo.InvariantCulture),
            detail.GetProperty("allowedBadDenominator").GetString());
        Assert.Equal(2, sink.Delivered.Count);
        var terminal = sink.Delivered[1];
        Assert.Equal("krpt.slo.failed", terminal.EventType);
        Assert.Equal("ASSERTION_CONTRADICTED", terminal.Status);
        Assert.Equal(envelope.CorrelationId, terminal.CorrelationId);
        Assert.Equal(envelope.CausationId, terminal.CausationId);
        Assert.Equal(result.Detail, terminal.Detail);
    }

    [Fact]
    public async Task Precancelled_request_emits_no_events()
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var sink = new AuditSink((audit, token) => Task.CompletedTask);

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Handler(sink).HandleAsync(Envelope(), cancellation.Token));

        Assert.Empty(sink.Attempts);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task Cancellation_immediately_after_started_delivers_correlated_terminal_audit(long badEvents)
    {
        using var cancellation = new CancellationTokenSource();
        var sink = new AuditSink((audit, token) =>
        {
            if (audit.EventType == "krpt.slo.started") cancellation.Cancel();
            else
            {
                Assert.True(token.CanBeCanceled);
                Assert.False(token.IsCancellationRequested);
                Assert.NotEqual(cancellation.Token, token);
            }
            return Task.CompletedTask;
        });
        var envelope = Envelope();

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Handler(sink, badEvents).HandleAsync(envelope, cancellation.Token));

        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Collection(sink.Delivered,
            started => Assert.Equal("krpt.slo.started", started.EventType),
            failed =>
            {
                Assert.Equal("krpt.slo.failed", failed.EventType);
                Assert.Equal("CANCELLED", failed.Status);
                Assert.Null(failed.Detail);
                Assert.Equal(envelope.CorrelationId, failed.CorrelationId);
                Assert.Equal(envelope.CausationId, failed.CausationId);
                Assert.Equal(envelope.TriggerId, failed.TriggerId);
                Assert.Equal(envelope.KrptId, failed.KrptId);
                Assert.NotEqual(default, failed.TimestampUtc);
                Assert.Equal(TimeSpan.Zero, failed.TimestampUtc.Offset);
            });
    }

    [Fact]
    public async Task Cancellation_during_refusal_without_started_attempt_has_no_cancellation_terminal()
    {
        using var cancellation = new CancellationTokenSource();
        var sink = new AuditSink((audit, token) =>
        {
            cancellation.Cancel();
            return Task.CompletedTask;
        });

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Handler(sink).HandleAsync(Envelope() with { EntityId = null }, cancellation.Token));

        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Equal("krpt.slo.refused", Assert.Single(sink.Attempts).EventType);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Cancelled_completed_publication_never_returns_ran_or_exposes_sink_exception(bool throws)
    {
        using var cancellation = new CancellationTokenSource();
        var sinkError = new OperationCanceledException("secret-sink-cancellation", new IOException("secret-inner"));
        var sink = new AuditSink((audit, token) =>
        {
            if (audit.EventType != "krpt.slo.completed") return Task.CompletedTask;
            cancellation.Cancel();
            return throws ? Task.FromException(sinkError) : Task.CompletedTask;
        });

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Handler(sink).HandleAsync(Envelope(), cancellation.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.NotSame(sinkError, error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("secret", error.ToString());
        Assert.Collection(sink.Attempts,
            started => Assert.Equal("krpt.slo.started", started.EventType),
            completed => Assert.Equal("krpt.slo.completed", completed.EventType),
            cancelled => Assert.Equal("CANCELLED", cancelled.Status));
        Assert.NotEqual(cancellation.Token, sink.Tokens[2]);
    }

    [Theory]
    [InlineData("krpt.slo.started")]
    [InlineData("krpt.slo.completed")]
    public async Task Noncompleting_normal_publication_is_bounded_by_caller_cancellation(string eventType)
    {
        using var cancellation = new CancellationTokenSource();
        var entered = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var pendingDelivery = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink((audit, token) =>
        {
            if (audit.EventType != eventType) return Task.CompletedTask;
            entered.TrySetResult(true);
            return pendingDelivery.Task;
        });
        var execution = Handler(sink).HandleAsync(Envelope(), cancellation.Token);

        try
        {
            await entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            cancellation.Cancel();
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                execution.WaitAsync(KrptTestTimeouts.HarnessGuard));

            Assert.Equal(cancellation.Token, error.CancellationToken);
            Assert.Null(error.InnerException);
            Assert.False(pendingDelivery.Task.IsCompleted);
            Assert.Equal("CANCELLED", sink.Attempts.Last().Status);
            Assert.NotEqual(cancellation.Token, sink.Tokens.Last());
            Assert.DoesNotContain(sink.Delivered, audit => audit.EventType == eventType);
        }
        finally
        {
            pendingDelivery.TrySetCanceled();
        }
    }

    [Fact]
    public async Task Sink_cancelled_completed_publication_without_caller_cancellation_is_sanitized()
    {
        using var cancellation = new CancellationTokenSource();
        var sinkError = new OperationCanceledException("secret-sink-cancellation");
        var sink = new AuditSink((audit, token) => audit.EventType == "krpt.slo.completed"
            ? Task.FromException(sinkError) : Task.CompletedTask);

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Handler(sink).HandleAsync(Envelope(), cancellation.Token));

        Assert.False(cancellation.IsCancellationRequested);
        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.NotSame(sinkError, error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("secret", error.ToString());
        Assert.Equal(2, sink.Attempts.Count);
        Assert.Equal("krpt.slo.completed", sink.Attempts[1].EventType);
        Assert.Equal("krpt.slo.started", Assert.Single(sink.Delivered).EventType);
    }

    [Fact]
    public async Task Cancellation_terminal_sink_cancellation_is_sanitized_with_caller_token()
    {
        using var cancellation = new CancellationTokenSource();
        var sinkError = new OperationCanceledException("secret-terminal-cancellation");
        var sink = new AuditSink((audit, token) =>
        {
            if (audit.EventType != "krpt.slo.started") return Task.FromException(sinkError);
            cancellation.Cancel();
            return Task.CompletedTask;
        });

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Handler(sink).HandleAsync(Envelope(), cancellation.Token));

        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.NotSame(sinkError, error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("secret", error.ToString());
        Assert.Equal("CANCELLED", sink.Attempts.Last().Status);
    }

    [Fact]
    public async Task Cancellation_terminal_delivery_failure_propagates_without_retry()
    {
        using var cancellation = new CancellationTokenSource();
        var deliveryError = new IOException("private-sink", new Exception("private-inner"));
        var sink = new AuditSink((audit, token) =>
        {
            if (audit.EventType == "krpt.slo.started")
            {
                cancellation.Cancel();
                return Task.CompletedTask;
            }
            return Task.FromException(deliveryError);
        });

        var error = await Assert.ThrowsAsync<IOException>(() =>
            Handler(sink).HandleAsync(Envelope(), cancellation.Token));

        Assert.NotSame(deliveryError, error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString());
        Assert.Equal("krpt.slo.started", Assert.Single(sink.Delivered).EventType);
        Assert.Equal(2, sink.Attempts.Count);
        Assert.Equal("CANCELLED", sink.Attempts[1].Status);
        Assert.NotEqual(cancellation.Token, sink.Tokens[1]);
    }

    [Fact]
    public async Task Cancellation_terminal_delivery_is_bounded_even_when_sink_ignores_token()
    {
        using var cancellation = new CancellationTokenSource();
        var pendingDelivery = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink((audit, token) =>
        {
            if (audit.EventType == "krpt.slo.started")
            {
                cancellation.Cancel();
                return Task.CompletedTask;
            }
            return pendingDelivery.Task;
        });

        try
        {
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                Handler(sink).HandleAsync(Envelope(), cancellation.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));

            Assert.Equal(2, sink.Attempts.Count);
            Assert.Equal("CANCELLED", sink.Attempts[1].Status);
            Assert.True(sink.Tokens[1].IsCancellationRequested);
            Assert.NotEqual(cancellation.Token, sink.Tokens[1]);
            Assert.Single(sink.Delivered);
        }
        finally
        {
            pendingDelivery.TrySetCanceled();
        }
    }

    [Theory]
    [InlineData(1, "krpt.slo.failed", "ASSERTION_CONTRADICTED")]
    [InlineData(2, "krpt.slo.completed", "BREACH_SUPPORTED")]
    public async Task Normal_terminal_delivery_failure_never_returns_a_result(
        long badEvents, string eventType, string status)
    {
        var deliveryError = new IOException("private-sink", new Exception("private-inner"));
        var sink = new AuditSink((audit, token) => audit.EventType == "krpt.slo.started"
            ? Task.CompletedTask : Task.FromException(deliveryError));

        var error = await Assert.ThrowsAsync<IOException>(() =>
            Handler(sink, badEvents).HandleAsync(Envelope()));

        Assert.NotSame(deliveryError, error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString());
        Assert.Single(sink.Delivered);
        Assert.Equal(2, sink.Attempts.Count);
        Assert.Equal(eventType, sink.Attempts[1].EventType);
        Assert.Equal(status, sink.Attempts[1].Status);
    }
}