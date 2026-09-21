using System.Text.Json;
using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.Extensions.Logging;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40ReconTests
{
    private const string Secret = "secret-bearing-sink-message";

    private sealed class RecordingLogger : ILogger<KrptReconMatchHandler>
    {
        public List<(LogLevel Level, string Message, Exception? Error)> Entries { get; } = [];
        public Func<LogLevel, KrptReconAudit, bool>? ThrowOn { get; init; }
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
            Func<TState, Exception?, string> formatter)
        {
            var message = formatter(state, exception);
            Entries.Add((logLevel, message, exception));
            if (ThrowOn?.Invoke(logLevel, JsonSerializer.Deserialize<KrptReconAudit>(message)!) == true)
                throw new InvalidOperationException(Secret, new IOException(Secret));
        }
    }

    private sealed class Sink : IKrptReconAuditSink
    {
        public List<KrptReconAudit> Events { get; } = [];
        public List<CancellationToken> Tokens { get; } = [];
        public Func<KrptReconAudit, CancellationToken, Task>? Publish { get; init; }
        public Task PublishAsync(KrptReconAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            Tokens.Add(ct);
            return Publish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static IKrptTriggerHandler Handler(bool match, SnapshotComparisonRequest request, Sink sink, RecordingLogger logger) =>
        match ? new KrptReconMatchHandler(request, sink, logger) : new KrptReconMismatchHandler(request, sink, logger);

    private static void AssertSanitizedFailure(RecordingLogger logger, string correlation, string status, Exception error)
    {
        Assert.DoesNotContain(Secret, error.ToString());
        Assert.Null(error.InnerException);
        Assert.All(logger.Entries, entry =>
        {
            Assert.Null(entry.Error);
            Assert.DoesNotContain(Secret, entry.Message);
        });
        Assert.Contains(logger.Entries, entry => entry.Level == LogLevel.Error &&
            JsonSerializer.Deserialize<KrptReconAudit>(entry.Message) is { } audit &&
            audit.CorrelationId == correlation && audit.Status == status && audit.EventType == "krpt.recon.failed");
    }

    [Theory]
    [InlineData("correlation", "bad\r\nidentity")]
    [InlineData("cause", "bad\tidentity")]
    [InlineData("krpt", "bad\0identity")]
    [InlineData("cause", "bad\u007fidentity")]
    [InlineData("correlation", "bad\u0085identity")]
    [InlineData("requestCorrelation", "bad\nidentity")]
    [InlineData("requestCause", "bad\nidentity")]
    public async Task InvalidControlChars_never_reach_sink(string field, string invalid)
    {
        var request = KrptReconHandlerTests.Request();
        var envelope = KrptReconHandlerTests.Envelope(request, true);
        request = field switch
        {
            "requestCorrelation" => request with { CorrelationId = invalid },
            "requestCause" => request with { CausationId = invalid },
            _ => request,
        };
        envelope = field switch
        {
            "correlation" => envelope with { CorrelationId = invalid },
            "cause" => envelope with { CausationId = invalid },
            "krpt" => envelope with { KrptId = invalid },
            _ => envelope,
        };
        var sink = new Sink();
        var logger = new RecordingLogger();
        var error = await Assert.ThrowsAsync<ArgumentException>(() => Handler(true, request, sink, logger).HandleAsync(envelope));
        Assert.Empty(sink.Events);
        AssertSanitizedFailure(logger, "correlation", "INVALID_IDENTITY", error);
        Assert.DoesNotContain(invalid, error.ToString());
    }

    [Fact]
    public async Task Malformed_or_unbounded_identity_never_reaches_sink()
    {
        foreach (var invalid in new[] { "", " ", new string('x', 513), "bad" + (char)0xd800 })
        {
            var request = KrptReconHandlerTests.Request();
            var sink = new Sink();
            await Assert.ThrowsAsync<ArgumentException>(() => Handler(true, request, sink, new RecordingLogger())
                .HandleAsync(KrptReconHandlerTests.Envelope(request, true) with { CausationId = invalid }));
            Assert.Empty(sink.Events);
        }
    }

    [Theory]
    [InlineData(true, "COMPARING")]
    [InlineData(true, "MATCH_SUPPORTED")]
    [InlineData(false, "MISMATCH_SUPPORTED")]
    [InlineData(true, "CONTEXT_MISMATCH")]
    [InlineData(true, "UNSUPPORTED_MODE")]
    [InlineData(true, "INVALID_EVIDENCE")]
    public async Task RawSinkFailure_is_sanitized_and_logged_without_success(bool match, string failureStatus)
    {
        var request = KrptReconHandlerTests.Request(failureStatus == "INVALID_EVIDENCE" ? "NaN" : match ? "10.00" : "12.00");
        var envelope = KrptReconHandlerTests.Envelope(request, match);
        if (failureStatus == "CONTEXT_MISMATCH") envelope = envelope with { OrganizationId = "other" };
        if (failureStatus == "UNSUPPORTED_MODE") envelope = envelope with { ExecutionMode = KrptExecutionMode.Observe };
        var sink = new Sink { Publish = (audit, _) => audit.Status == failureStatus
            ? Task.FromException(new InvalidOperationException(Secret, new IOException(Secret))) : Task.CompletedTask };
        var logger = new RecordingLogger();
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => Handler(match, request, sink, logger).HandleAsync(envelope));
        AssertSanitizedFailure(logger, request.CorrelationId, "AUDIT_DELIVERY_FAILED", error);
        Assert.Equal(failureStatus, sink.Events[^1].Status);
        Assert.DoesNotContain(Secret, JsonSerializer.Serialize(sink.Events));
    }

    [Fact]
    public async Task Unrelated_sink_cancellation_is_a_sanitized_delivery_failure()
    {
        var request = KrptReconHandlerTests.Request();
        var sink = new Sink { Publish = (_, _) => throw new OperationCanceledException(Secret) };
        var logger = new RecordingLogger();
        var error = await Assert.ThrowsAsync<IOException>(() => Handler(true, request, sink, logger)
            .HandleAsync(KrptReconHandlerTests.Envelope(request, true)));
        AssertSanitizedFailure(logger, request.CorrelationId, "AUDIT_DELIVERY_FAILED", error);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Cancellation_preserves_caller_token_and_emits_terminal_audit(bool match)
    {
        using var cancellation = new CancellationTokenSource();
        var request = KrptReconHandlerTests.Request();
        var sink = new Sink { Publish = (audit, _) =>
        {
            if (audit.Status == "COMPARING")
            {
                cancellation.Cancel();
                throw new OperationCanceledException(Secret, cancellation.Token);
            }
            return Task.CompletedTask;
        } };
        var logger = new RecordingLogger();
        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Handler(match, request, sink, logger)
            .HandleAsync(KrptReconHandlerTests.Envelope(request, match), cancellation.Token));
        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
        Assert.NotEqual(cancellation.Token, sink.Tokens[^1]);
        Assert.True(sink.Tokens[^1].CanBeCanceled);
        AssertSanitizedFailure(logger, request.CorrelationId, "AUDIT_CANCELLED", error);
    }

    [Theory]
    [InlineData(true, "CONTEXT_MISMATCH")]
    [InlineData(false, "CONTEXT_MISMATCH")]
    [InlineData(true, "UNSUPPORTED_MODE")]
    [InlineData(false, "UNSUPPORTED_MODE")]
    [InlineData(true, "INVALID_EVIDENCE")]
    [InlineData(false, "INVALID_EVIDENCE")]
    [InlineData(true, "ASSERTION_NOT_SUPPORTED")]
    [InlineData(false, "ASSERTION_NOT_SUPPORTED")]
    [InlineData(true, "COMPARING")]
    [InlineData(false, "COMPARING")]
    [InlineData(true, "MATCH_SUPPORTED")]
    [InlineData(false, "MISMATCH_SUPPORTED")]
    public async Task Sink_cancelling_then_returning_completed_task_never_returns_result(bool match, string cancellationStatus)
    {
        using var cancellation = new CancellationTokenSource();
        var amount = cancellationStatus == "INVALID_EVIDENCE" ? "NaN"
            : cancellationStatus == "ASSERTION_NOT_SUPPORTED" ? (match ? "12.00" : "10.00")
            : match ? "10.00" : "12.00";
        var request = KrptReconHandlerTests.Request(amount);
        var envelope = KrptReconHandlerTests.Envelope(request, match);
        if (cancellationStatus == "CONTEXT_MISMATCH") envelope = envelope with { OrganizationId = "other" };
        if (cancellationStatus == "UNSUPPORTED_MODE") envelope = envelope with { ExecutionMode = KrptExecutionMode.Observe };
        var sink = new Sink { Publish = (audit, _) =>
        {
            if (audit.Status == cancellationStatus) cancellation.Cancel();
            return Task.CompletedTask;
        } };
        var logger = new RecordingLogger();

        var error = await Assert.ThrowsAsync<OperationCanceledException>(() => Handler(match, request, sink, logger)
            .HandleAsync(envelope, cancellation.Token)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Equal("Snapshot comparison cancelled.", error.Message);
        var expectedStatuses = cancellationStatus is "CONTEXT_MISMATCH" or "UNSUPPORTED_MODE" or "COMPARING"
            ? new[] { cancellationStatus, "CANCELLED" }
            : new[] { "COMPARING", cancellationStatus, "CANCELLED" };
        Assert.Equal(expectedStatuses, sink.Events.Select(audit => audit.Status));
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.TriggerId, audit.TriggerId);
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
        });
        Assert.Equal("krpt.recon.failed", sink.Events[^1].EventType);
        Assert.Equal(sink.Events.Count, sink.Tokens.Count);
        Assert.All(sink.Tokens.Take(sink.Tokens.Count - 1), token => Assert.Equal(cancellation.Token, token));
        Assert.NotEqual(cancellation.Token, sink.Tokens[^1]);
        Assert.True(sink.Tokens[^1].CanBeCanceled);
        Assert.False(sink.Tokens[^1].IsCancellationRequested);
        AssertSanitizedFailure(logger, request.CorrelationId, "AUDIT_CANCELLED", error);
    }

    [Fact]
    public async Task Cancellation_audit_failure_remains_visible_and_never_leaks_sink_error()
    {
        using var cancellation = new CancellationTokenSource();
        var request = KrptReconHandlerTests.Request();
        var sink = new Sink { Publish = (audit, _) =>
        {
            if (audit.Status == "CANCELLED") throw new IOException(Secret);
            cancellation.Cancel();
            return Task.CompletedTask;
        } };
        var logger = new RecordingLogger();
        var error = await Assert.ThrowsAsync<IOException>(() => Handler(true, request, sink, logger)
            .HandleAsync(KrptReconHandlerTests.Envelope(request, true), cancellation.Token));
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
        AssertSanitizedFailure(logger, request.CorrelationId, "AUDIT_DELIVERY_FAILED", error);
    }

    [Fact]
    public async Task Precancelled_request_does_not_publish_or_compare()
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var request = KrptReconHandlerTests.Request();
        var sink = new Sink();
        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptReconMatchHandler(request, sink).HandleAsync(KrptReconHandlerTests.Envelope(request, true), cancellation.Token));
        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData(true, "COMPARING")]
    [InlineData(true, "MATCH_SUPPORTED")]
    [InlineData(false, "MISMATCH_SUPPORTED")]
    [InlineData(true, "CONTEXT_MISMATCH")]
    [InlineData(true, "UNSUPPORTED_MODE")]
    [InlineData(true, "INVALID_EVIDENCE")]
    public async Task Information_logger_failure_still_publishes_and_never_returns_success(bool match, string failureStatus)
    {
        var request = KrptReconHandlerTests.Request(failureStatus == "INVALID_EVIDENCE" ? "NaN" : match ? "10.00" : "12.00");
        var envelope = KrptReconHandlerTests.Envelope(request, match);
        if (failureStatus == "CONTEXT_MISMATCH") envelope = envelope with { OrganizationId = "other" };
        if (failureStatus == "UNSUPPORTED_MODE") envelope = envelope with { ExecutionMode = KrptExecutionMode.Observe };
        var sink = new Sink();
        var logger = new RecordingLogger { ThrowOn = (level, audit) => level == LogLevel.Information && audit.Status == failureStatus };

        var error = await Assert.ThrowsAsync<IOException>(() => Handler(match, request, sink, logger).HandleAsync(envelope));

        Assert.Equal("Reconciliation audit logging failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain(Secret, error.ToString());
        Assert.Equal(failureStatus, sink.Events[^1].Status);
        Assert.Equal(sink.Events.Count, logger.Entries.Count);
        Assert.DoesNotContain(logger.Entries, entry => entry.Level == LogLevel.Error);
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(false, false)]
    public async Task Throwing_logger_cannot_replace_sanitized_sink_failure(bool throwInformation, bool invalidOperation)
    {
        var request = KrptReconHandlerTests.Request();
        var sink = new Sink { Publish = (_, _) => throw (invalidOperation
            ? new InvalidOperationException(Secret, new IOException(Secret)) : new IOException(Secret)) };
        var logger = new RecordingLogger { ThrowOn = (level, _) => throwInformation || level == LogLevel.Error };

        var error = await Record.ExceptionAsync(() => Handler(true, request, sink, logger)
            .HandleAsync(KrptReconHandlerTests.Envelope(request, true)));

        if (invalidOperation) Assert.IsType<InvalidOperationException>(error);
        else Assert.IsType<IOException>(error);
        Assert.Equal("Reconciliation audit delivery failed.", error!.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain(Secret, error.ToString());
        Assert.Equal("COMPARING", Assert.Single(sink.Events).Status);
        Assert.Equal(throwInformation ? 1 : 2, logger.Entries.Count);
        Assert.All(logger.Entries, entry => Assert.DoesNotContain(Secret, entry.Message));
    }

    [Fact]
    public async Task Invalid_identity_error_logger_failure_is_sanitized_without_retry_or_publication()
    {
        var request = KrptReconHandlerTests.Request();
        var sink = new Sink();
        var logger = new RecordingLogger { ThrowOn = (_, _) => true };

        var error = await Assert.ThrowsAsync<ArgumentException>(() => Handler(true, request, sink, logger)
            .HandleAsync(KrptReconHandlerTests.Envelope(request, true) with { CorrelationId = "bad\nidentity" }));

        Assert.Empty(sink.Events);
        Assert.Single(logger.Entries);
        AssertSanitizedFailure(logger, request.CorrelationId, "INVALID_IDENTITY", error);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Throwing_cancellation_error_logger_still_attempts_terminal_audit(bool match)
    {
        using var cancellation = new CancellationTokenSource();
        var request = KrptReconHandlerTests.Request();
        var sink = new Sink { Publish = (audit, _) =>
        {
            if (audit.Status == "COMPARING")
            {
                cancellation.Cancel();
                throw new OperationCanceledException(Secret, cancellation.Token);
            }
            return Task.CompletedTask;
        } };
        var logger = new RecordingLogger { ThrowOn = (level, _) => level == LogLevel.Error };

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Handler(match, request, sink, logger)
            .HandleAsync(KrptReconHandlerTests.Envelope(request, match), cancellation.Token));

        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Equal(new[] { "COMPARING", "CANCELLED" }, sink.Events.Select(audit => audit.Status));
        Assert.Single(logger.Entries.Where(entry => entry.Level == LogLevel.Error));
        AssertSanitizedFailure(logger, request.CorrelationId, "AUDIT_CANCELLED", error);
    }

    [Fact]
    public async Task Terminal_information_logger_failure_still_publishes_and_is_not_successful_cancellation()
    {
        using var cancellation = new CancellationTokenSource();
        var request = KrptReconHandlerTests.Request();
        var sink = new Sink { Publish = (audit, _) =>
        {
            if (audit.Status == "COMPARING") cancellation.Cancel();
            return Task.CompletedTask;
        } };
        var logger = new RecordingLogger { ThrowOn = (_, audit) => audit.Status == "CANCELLED" };

        var error = await Assert.ThrowsAsync<IOException>(() => Handler(true, request, sink, logger)
            .HandleAsync(KrptReconHandlerTests.Envelope(request, true), cancellation.Token));

        Assert.Equal("Reconciliation audit logging failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain(Secret, error.ToString());
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
    }

    [Theory]
    [InlineData(true, false)]
    [InlineData(false, true)]
    public async Task Noncompleting_terminal_audit_times_out_with_fresh_caller_cancellation(bool match, bool throwErrorLogger)
    {
        using var cancellation = new CancellationTokenSource();
        var neverCompletes = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var request = KrptReconHandlerTests.Request();
        var original = new OperationCanceledException(Secret, cancellation.Token);
        var sink = new Sink { Publish = (audit, _) =>
        {
            if (audit.Status == "CANCELLED") return neverCompletes.Task;
            cancellation.Cancel();
            throw original;
        } };
        var logger = new RecordingLogger { ThrowOn = (level, _) => throwErrorLogger && level == LogLevel.Error };

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Handler(match, request, sink, logger)
            .HandleAsync(KrptReconHandlerTests.Envelope(request, match), cancellation.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.NotSame(original, error);
        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Equal("Snapshot comparison cancelled; terminal audit timed out.", error.Message);
        Assert.Equal(new[] { "COMPARING", "CANCELLED" }, sink.Events.Select(audit => audit.Status));
        Assert.NotEqual(cancellation.Token, sink.Tokens[^1]);
        Assert.True(sink.Tokens[^1].IsCancellationRequested);
        Assert.False(neverCompletes.Task.IsCompleted);
        Assert.Equal(2, logger.Entries.Count(entry => entry.Level == LogLevel.Error));
        AssertSanitizedFailure(logger, request.CorrelationId, "AUDIT_CANCELLED", error);
    }
}