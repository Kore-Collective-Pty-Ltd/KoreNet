using System.Text.Json;
using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.Extensions.Logging;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40UetrCompletionTests
{
    private const string Uetr = "123e4567-e89b-42d3-a456-426614174000";
    private const string OtherUetr = "123e4567-e89b-42d3-a456-426614174001";
    private const string ProviderText = "private-provider-diagnostic";
    private static readonly DateTimeOffset Timestamp = new(2026, 9, 12, 0, 0, 0, TimeSpan.Zero);

    private sealed class Sink : IKrptUetrAuditSink
    {
        public List<KrptUetrAudit> Attempts { get; } = [];
        public List<CancellationToken> Tokens { get; } = [];
        public Func<KrptUetrAudit, CancellationToken, Task> Publish { get; init; } = (_, _) => Task.CompletedTask;

        public Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
        {
            Attempts.Add(audit);
            Tokens.Add(ct);
            return Publish(audit, ct);
        }
    }

    private sealed class RecordingLogger : ILogger<KrptUetrMatchedHandler>
    {
        public List<string> Entries { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel level) => true;
        public void Log<TState>(LogLevel level, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter) =>
            Entries.Add(formatter(state, exception));
    }

    private static KrptEnvelope Envelope(bool unmatched = false) => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(unmatched ? KrptUetrUnmatchedHandler.Id : KrptUetrMatchedHandler.Id),
        KrptExecutionMode.Validate) with
    {
        OrganizationId = "tenant-a", EntityId = "transaction-1", CreatedAt = Timestamp,
        EvidenceReferences = ["source-record-1", "source-record-2"], CausationId = "request-cause",
        AuditClassification = "FINANCIAL", DataClassification = "RESTRICTED",
    };

    private static IKrptTriggerHandler Handler(bool unmatched, Sink sink, RecordingLogger logger)
    {
        var evidence = new KrptUetrComparisonEvidence(
            new(Uetr, "source-record-1", "internal", "tenant-a", "transaction-1", Timestamp.AddMinutes(-1)),
            new(unmatched ? OtherUetr : Uetr, "source-record-2", "statement", "tenant-a", "transaction-1", Timestamp.AddSeconds(-1)));
        return unmatched
            ? new KrptUetrUnmatchedHandler(evidence, sink, logger)
            : new KrptUetrMatchedHandler(evidence, sink, logger);
    }

    private static void AssertCancelled(OperationCanceledException exception, CancellationToken callerToken, RecordingLogger logger)
    {
        Assert.Equal(callerToken, exception.CancellationToken);
        Assert.Null(exception.InnerException);
        Assert.DoesNotContain(ProviderText, exception.ToString());
        Assert.All(logger.Entries, entry => Assert.DoesNotContain(ProviderText, entry));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Cancel_and_return_during_completion_never_returns_success(bool unmatched)
    {
        using var caller = new CancellationTokenSource();
        var logger = new RecordingLogger();
        var envelope = Envelope(unmatched);
        var sink = new Sink
        {
            Publish = (audit, _) =>
            {
                if (audit.Status is "IDENTIFIERS_MATCH" or "ValueMismatch") caller.Cancel();
                return Task.CompletedTask;
            },
        };

        var exception = await Assert.ThrowsAsync<OperationCanceledException>(() =>
            Handler(unmatched, sink, logger).HandleAsync(envelope, caller.Token));

        AssertCancelled(exception, caller.Token, logger);
        Assert.Equal(3, sink.Attempts.Count);
        Assert.Equal(unmatched ? "krpt.uetr.failed" : "krpt.uetr.completed", sink.Attempts[1].EventType);
        Assert.Equal("krpt.uetr.failed", sink.Attempts[^1].EventType);
        Assert.Equal("CANCELLED", sink.Attempts[^1].Status);
        Assert.NotEqual(caller.Token, sink.Tokens[^1]);
        Assert.True(sink.Tokens[^1].CanBeCanceled);
        Assert.All(sink.Attempts, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(envelope.TriggerId, audit.TriggerId);
        });
    }

    [Theory]
    [InlineData("VALIDATING_SUPPLIED_EVIDENCE")]
    [InlineData("IDENTIFIERS_MATCH")]
    public async Task Pending_audit_ignoring_caller_token_does_not_block_cancellation(string status)
    {
        using var caller = new CancellationTokenSource();
        var entered = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var logger = new RecordingLogger();
        var sink = new Sink
        {
            Publish = (audit, _) =>
            {
                if (audit.Status != status) return Task.CompletedTask;
                entered.TrySetResult(true);
                return pending.Task;
            },
        };
        var operation = Handler(false, sink, logger).HandleAsync(Envelope(), caller.Token);
        try
        {
            await entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            caller.Cancel();
            var exception = await Assert.ThrowsAsync<OperationCanceledException>(() => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));
            AssertCancelled(exception, caller.Token, logger);
            Assert.Equal("CANCELLED", sink.Attempts[^1].Status);
            Assert.Single(sink.Attempts.Where(audit => audit.Status == "CANCELLED"));
        }
        finally
        {
            pending.TrySetResult(true);
            caller.Cancel();
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Provider_cancellation_is_replaced_with_fresh_caller_exception(bool synchronous)
    {
        using var caller = new CancellationTokenSource();
        var providerException = new OperationCanceledException(ProviderText, new IOException(ProviderText), CancellationToken.None);
        var logger = new RecordingLogger();
        var sink = new Sink
        {
            Publish = (audit, _) =>
            {
                if (audit.EventType != "krpt.uetr.completed") return Task.CompletedTask;
                caller.Cancel();
                if (synchronous) throw providerException;
                return Task.FromException(providerException);
            },
        };

        var exception = await Assert.ThrowsAsync<OperationCanceledException>(() =>
            Handler(false, sink, logger).HandleAsync(Envelope(), caller.Token));

        Assert.NotSame(providerException, exception);
        AssertCancelled(exception, caller.Token, logger);
        Assert.Equal("CANCELLED", sink.Attempts[^1].Status);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Terminal_audit_failure_is_visible_and_preserves_sanitized_caller_cancellation(bool providerCancellation)
    {
        using var caller = new CancellationTokenSource();
        var logger = new RecordingLogger();
        var sink = new Sink
        {
            Publish = (audit, token) =>
            {
                if (audit.EventType == "krpt.uetr.completed") caller.Cancel();
                if (audit.Status != "CANCELLED") return Task.CompletedTask;
                Assert.False(token.IsCancellationRequested);
                return Task.FromException(providerCancellation
                    ? new OperationCanceledException(ProviderText, token)
                    : new IOException(ProviderText));
            },
        };

        var exception = await Assert.ThrowsAsync<OperationCanceledException>(() =>
            Handler(false, sink, logger).HandleAsync(Envelope(), caller.Token));

        AssertCancelled(exception, caller.Token, logger);
        Assert.Contains("terminal audit delivery failed", exception.Message);
        Assert.Contains(logger.Entries, entry => entry.Contains("CANCELLED", StringComparison.Ordinal));
        Assert.Single(sink.Attempts.Where(audit => audit.Status == "CANCELLED"));
    }

    [Fact]
    public async Task Terminal_audit_ignoring_timeout_is_bounded_without_retry()
    {
        using var caller = new CancellationTokenSource();
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var logger = new RecordingLogger();
        var sink = new Sink
        {
            Publish = (audit, _) =>
            {
                if (audit.EventType == "krpt.uetr.completed") caller.Cancel();
                return audit.Status == "CANCELLED" ? pending.Task : Task.CompletedTask;
            },
        };
        try
        {
            var exception = await Assert.ThrowsAsync<OperationCanceledException>(() =>
                Handler(false, sink, logger).HandleAsync(Envelope(), caller.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
            AssertCancelled(exception, caller.Token, logger);
            Assert.True(sink.Tokens[^1].IsCancellationRequested);
            Assert.Contains("terminal audit delivery failed", exception.Message);
            Assert.Single(sink.Attempts.Where(audit => audit.Status == "CANCELLED"));
        }
        finally
        {
            pending.TrySetResult(true);
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Uncancelled_assertion_semantics_are_unchanged(bool unmatched)
    {
        var sink = new Sink();
        var result = await Handler(unmatched, sink, new RecordingLogger()).HandleAsync(Envelope(unmatched));

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(!unmatched, detail.RootElement.GetProperty("matched").GetBoolean());
        Assert.True(detail.RootElement.GetProperty("assertionSupported").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("settlementVerified").GetBoolean());
        Assert.Equal(2, sink.Attempts.Count);
        Assert.Equal(unmatched ? "krpt.uetr.failed" : "krpt.uetr.completed", sink.Attempts[^1].EventType);
        Assert.Equal(unmatched ? "ValueMismatch" : "IDENTIFIERS_MATCH", sink.Attempts[^1].Status);
    }
}