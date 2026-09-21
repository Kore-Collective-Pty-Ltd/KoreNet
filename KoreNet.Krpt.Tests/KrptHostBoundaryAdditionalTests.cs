using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptHostBoundaryAdditionalTests
{
    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id)]
    [InlineData(KrptSystemReadinessHandler.Id)]
    [InlineData(KrptSystemLivenessHandler.Id)]
    public async Task Precancelled_request_does_not_start_audit_or_checks(string triggerId)
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var checks = new SyntheticChecks();
        var sink = new SyntheticAuditSink();

        var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Handler(triggerId, checks, sink).HandleAsync(Envelope(triggerId), cancellation.Token));

        Assert.Equal(cancellation.Token, failure.CancellationToken);
        Assert.Equal(0, checks.Calls);
        Assert.Empty(sink.Attempts);
        Assert.Empty(sink.Completed);
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck")]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness")]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness")]
    public async Task Cancellation_during_check_emits_terminal_audit_with_independent_token(string triggerId, string eventPrefix)
    {
        using var cancellation = new CancellationTokenSource();
        var checks = new SyntheticChecks
        {
            OnCheck = token =>
            {
                cancellation.Cancel();
                return Task.FromCanceled(token);
            },
        };
        var sink = new SyntheticAuditSink();
        var envelope = Envelope(triggerId);

        var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            Handler(triggerId, checks, sink).HandleAsync(envelope, cancellation.Token));

        Assert.Equal(cancellation.Token, failure.CancellationToken);
        Assert.Equal(cancellation.Token, checks.ReceivedToken);
        Assert.Equal(1, checks.Calls);
        Assert.Collection(sink.Attempts,
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.failed", "CANCELLED"));
        Assert.Equal(sink.Attempts, sink.Completed);
        Assert.Equal(2, sink.Tokens.Count);
        Assert.Equal(cancellation.Token, sink.Tokens[0]);
        Assert.NotEqual(cancellation.Token, sink.Tokens[1]);
        Assert.True(sink.Tokens[1].CanBeCanceled);
        Assert.False(sink.Tokens[1].IsCancellationRequested);
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck")]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness")]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness")]
    public async Task Noncooperative_check_cancellation_emits_terminal_audit_before_probe_completes(string triggerId, string eventPrefix)
    {
        using var cancellation = new CancellationTokenSource();
        var checkEntered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var checkRelease = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var checks = new SyntheticChecks
        {
            OnCheck = _ =>
            {
                checkEntered.SetResult();
                return checkRelease.Task;
            },
        };
        var sink = new SyntheticAuditSink();
        var envelope = Envelope(triggerId);
        var operation = Handler(triggerId, checks, sink).HandleAsync(envelope, cancellation.Token);

        try
        {
            await checkEntered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            Assert.False(operation.IsCompleted);
            cancellation.Cancel();

            var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation)
                .WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.False(checkRelease.Task.IsCompleted);
            Assert.Equal(cancellation.Token, failure.CancellationToken);
            Assert.Equal("System health checks cancelled.", failure.Message);
            Assert.Null(failure.InnerException);
            Assert.Equal(1, checks.Calls);
            Assert.Equal(cancellation.Token, checks.ReceivedToken);
            Assert.Collection(sink.Completed,
                audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
                audit => AssertAudit(audit, envelope, $"{eventPrefix}.failed", "CANCELLED"));
            Assert.Equal(sink.Attempts, sink.Completed);
            Assert.Equal(2, sink.Tokens.Count);
            Assert.Equal(cancellation.Token, sink.Tokens[0]);
            Assert.NotEqual(cancellation.Token, sink.Tokens[1]);
            Assert.True(sink.Tokens[1].CanBeCanceled);
            Assert.False(sink.Tokens[1].IsCancellationRequested);
        }
        finally
        {
            checkRelease.TrySetResult();
        }
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck")]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness")]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness")]
    public async Task Delayed_cancellation_terminal_audit_preserves_correlation_and_cause(string triggerId, string eventPrefix)
    {
        using var cancellation = new CancellationTokenSource();
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        var terminalEntered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var terminalRelease = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var expected = new OperationCanceledException("PRIVATE_CANCELLATION_SECRET", CancellationToken.None);
        var checks = new SyntheticChecks
        {
            OnCheck = _ =>
            {
                cancellation.Cancel();
                return Task.FromException(expected);
            },
        };
        var sink = new SyntheticAuditSink
        {
            OnPublish = (audit, token) =>
            {
                if (audit.Status != "CANCELLED") return Task.CompletedTask;
                terminalEntered.SetResult();
                return terminalRelease.Task.WaitAsync(token);
            },
        };
        var envelope = Envelope(triggerId);
        var operation = Handler(triggerId, checks, sink).HandleAsync(envelope, cancellation.Token);

        try
        {
            await terminalEntered.Task.WaitAsync(deadline.Token);
            Assert.False(operation.IsCompleted);
            AssertAudit(Assert.Single(sink.Completed), envelope, $"{eventPrefix}.started", "CHECKING");
            terminalRelease.SetResult();

            var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation)
                .WaitAsync(deadline.Token);

            Assert.NotSame(expected, failure);
            Assert.Equal("System health checks cancelled.", failure.Message);
            Assert.Null(failure.InnerException);
            Assert.DoesNotContain("PRIVATE_", failure.ToString());
            Assert.Equal(cancellation.Token, failure.CancellationToken);
            Assert.Equal(1, checks.Calls);
            Assert.Collection(sink.Completed,
                audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
                audit => AssertAudit(audit, envelope, $"{eventPrefix}.failed", "CANCELLED"));
            Assert.Equal(sink.Attempts, sink.Completed);
            Assert.Equal(2, sink.Tokens.Count);
            Assert.NotEqual(cancellation.Token, sink.Tokens[1]);
            Assert.True(sink.Tokens[1].CanBeCanceled);
            Assert.False(sink.Tokens[1].IsCancellationRequested);
        }
        finally
        {
            terminalRelease.TrySetResult();
        }
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck")]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness")]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness")]
    public async Task Unrelated_cancellation_is_a_check_failure_not_caller_cancellation(string triggerId, string eventPrefix)
    {
        using var caller = new CancellationTokenSource();
        using var dependency = new CancellationTokenSource();
        dependency.Cancel();
        var expected = new OperationCanceledException("Synthetic dependency cancellation", dependency.Token);
        var checks = new SyntheticChecks { OnCheck = _ => Task.FromException(expected) };
        var sink = new SyntheticAuditSink();
        var envelope = Envelope(triggerId);

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(triggerId, checks, sink).HandleAsync(envelope, caller.Token));

        Assert.NotSame(expected, failure);
        Assert.Equal("System health checks failed.", failure.Message);
        Assert.Null(failure.InnerException);
        Assert.DoesNotContain(expected.Message, failure.ToString());
        Assert.False(caller.IsCancellationRequested);
        Assert.Equal(caller.Token, checks.ReceivedToken);
        Assert.Equal(1, checks.Calls);
        Assert.Collection(sink.Completed,
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.failed", "CHECK_FAILED"));
        Assert.Equal(2, sink.Attempts.Count);
        Assert.All(sink.Tokens, token => Assert.Equal(caller.Token, token));
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck")]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness")]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness")]
    public async Task Completion_audit_failure_propagates_after_checks_without_retry_or_success(string triggerId, string eventPrefix)
    {
        var expected = new IOException("PRIVATE_COMPLETION_SINK_SECRET", new Exception("PRIVATE_INNER_SECRET"));
        var checks = new SyntheticChecks();
        var logger = new SyntheticLogger();
        var sink = new SyntheticAuditSink
        {
            OnPublish = (audit, _) => audit.EventType == $"{eventPrefix}.completed"
                ? Task.FromException(expected) : Task.CompletedTask,
        };
        var envelope = Envelope(triggerId);

        var failure = await Assert.ThrowsAsync<IOException>(() =>
            Handler(triggerId, checks, sink, logger).HandleAsync(envelope));

        Assert.NotSame(expected, failure);
        Assert.Equal("System health-check audit publication failed.", failure.Message);
        AssertPrivateFailureRedacted(failure, sink, logger);
        Assert.Equal(1, checks.Calls);
        Assert.Collection(sink.Attempts,
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.completed", "Healthy"));
        AssertAudit(Assert.Single(sink.Completed), envelope, $"{eventPrefix}.started", "CHECKING");
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck")]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness")]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness")]
    public async Task Pending_completion_audit_is_awaited_and_caller_cancellation_propagates(string triggerId, string eventPrefix)
    {
        using var cancellation = new CancellationTokenSource();
        var completionEntered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var completionRelease = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var checks = new SyntheticChecks();
        var sink = new SyntheticAuditSink
        {
            OnPublish = (audit, token) =>
            {
                if (audit.EventType != $"{eventPrefix}.completed") return Task.CompletedTask;
                completionEntered.SetResult();
                return completionRelease.Task.WaitAsync(token);
            },
        };
        var envelope = Envelope(triggerId);
        var operation = Handler(triggerId, checks, sink).HandleAsync(envelope, cancellation.Token);

        try
        {
            await completionEntered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            Assert.False(operation.IsCompleted);
            Assert.Equal(1, checks.Calls);
            cancellation.Cancel();

            var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation);
            Assert.Equal(cancellation.Token, failure.CancellationToken);
            Assert.Collection(sink.Attempts,
                audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
                audit => AssertAudit(audit, envelope, $"{eventPrefix}.completed", "Healthy"),
                audit => AssertAudit(audit, envelope, $"{eventPrefix}.failed", "CANCELLED"));
            Assert.Collection(sink.Completed,
                audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
                audit => AssertAudit(audit, envelope, $"{eventPrefix}.failed", "CANCELLED"));
            Assert.Equal(cancellation.Token, sink.Tokens[0]);
            Assert.Equal(cancellation.Token, sink.Tokens[1]);
            Assert.NotEqual(cancellation.Token, sink.Tokens[2]);
            Assert.True(sink.Tokens[2].CanBeCanceled);
            Assert.False(sink.Tokens[2].IsCancellationRequested);
        }
        finally
        {
            completionRelease.TrySetResult();
        }
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck")]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness")]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness")]
    public async Task Final_sink_cancelling_then_returning_completed_task_never_returns_ran(string triggerId, string eventPrefix)
    {
        using var cancellation = new CancellationTokenSource();
        var checks = new SyntheticChecks();
        var sink = new SyntheticAuditSink
        {
            OnPublish = (audit, _) =>
            {
                if (audit.EventType == $"{eventPrefix}.completed") cancellation.Cancel();
                return Task.CompletedTask;
            },
        };
        var envelope = Envelope(triggerId);

        var failure = await Assert.ThrowsAsync<OperationCanceledException>(() =>
            Handler(triggerId, checks, sink).HandleAsync(envelope, cancellation.Token));

        Assert.Equal(cancellation.Token, failure.CancellationToken);
        Assert.Equal("System health checks cancelled.", failure.Message);
        Assert.Null(failure.InnerException);
        Assert.Equal(1, checks.Calls);
        Assert.Collection(sink.Completed,
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.completed", "Healthy"),
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.failed", "CANCELLED"));
        Assert.Equal(sink.Attempts, sink.Completed);
        Assert.Equal(cancellation.Token, sink.Tokens[0]);
        Assert.Equal(cancellation.Token, sink.Tokens[1]);
        Assert.NotEqual(cancellation.Token, sink.Tokens[2]);
        Assert.True(sink.Tokens[2].CanBeCanceled);
        Assert.False(sink.Tokens[2].IsCancellationRequested);
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck", true)]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness", true)]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness", true)]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck", false)]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness", false)]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness", false)]
    public async Task Logger_failure_publishes_redacted_failure_and_never_returns_success(
        string triggerId, string eventPrefix, bool failFirst)
    {
        var privateFailure = new IOException("PRIVATE_LOGGER_SECRET", new Exception("PRIVATE_INNER_SECRET"));
        var logger = new SyntheticLogger { OnLog = call => { if (call == (failFirst ? 1 : 2)) throw privateFailure; } };
        var checks = new SyntheticChecks();
        var sink = new SyntheticAuditSink();
        var envelope = Envelope(triggerId);

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(triggerId, checks, sink, logger).HandleAsync(envelope));

        Assert.Equal("System health-check audit logging failed.", failure.Message);
        AssertPrivateFailureRedacted(failure, sink, logger);
        Assert.Equal(failFirst ? 0 : 1, checks.Calls);
        Assert.Equal(failFirst ? 1 : 2, logger.Calls);
        Assert.Equal(failFirst ? 1 : 2, sink.Attempts.Count);
        Assert.Equal(sink.Attempts, sink.Completed);
        AssertAudit(sink.Completed[^1], envelope, $"{eventPrefix}.failed", "LOGGING_FAILED");
        Assert.DoesNotContain(sink.Attempts, audit => audit.EventType == $"{eventPrefix}.completed");
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck", false)]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness", false)]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness", false)]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck", true)]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness", true)]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness", true)]
    public async Task Private_probe_exception_is_sanitized_after_failure_audit(
        string triggerId, string eventPrefix, bool failTerminalLogger)
    {
        var privateFailure = new IOException("PRIVATE_PROBE_SECRET", new Exception("PRIVATE_INNER_SECRET"));
        var checks = new SyntheticChecks { OnCheck = _ => throw privateFailure };
        var sink = new SyntheticAuditSink();
        var logger = new SyntheticLogger
        {
            OnLog = call => { if (failTerminalLogger && call == 2) throw new IOException("PRIVATE_LOGGER_SECRET"); },
        };
        var envelope = Envelope(triggerId);

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(triggerId, checks, sink, logger).HandleAsync(envelope));

        Assert.NotSame(privateFailure, failure);
        Assert.Equal(failTerminalLogger ? "System health-check audit logging failed." : "System health checks failed.", failure.Message);
        AssertPrivateFailureRedacted(failure, sink, logger);
        Assert.Equal(1, checks.Calls);
        Assert.Collection(sink.Completed,
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.failed", failTerminalLogger ? "LOGGING_FAILED" : "CHECK_FAILED"));
        Assert.Equal(sink.Attempts, sink.Completed);
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, true)]
    [InlineData(KrptSystemReadinessHandler.Id, true)]
    [InlineData(KrptSystemLivenessHandler.Id, true)]
    [InlineData(KrptSystemHealthCheckHandler.Id, false)]
    [InlineData(KrptSystemReadinessHandler.Id, false)]
    [InlineData(KrptSystemLivenessHandler.Id, false)]
    public async Task Private_sink_exception_is_sanitized_even_when_logger_also_fails(string triggerId, bool failLogger)
    {
        var checks = new SyntheticChecks();
        var logger = new SyntheticLogger
        {
            OnLog = _ => { if (failLogger) throw new IOException("PRIVATE_LOGGER_SECRET"); },
        };
        var sink = new SyntheticAuditSink
        {
            OnPublish = (_, _) => throw new IOException("PRIVATE_SINK_SECRET", new Exception("PRIVATE_INNER_SECRET")),
        };

        var failure = await Assert.ThrowsAsync<IOException>(() =>
            Handler(triggerId, checks, sink, logger).HandleAsync(Envelope(triggerId)));

        Assert.Equal("System health-check audit publication failed.", failure.Message);
        AssertPrivateFailureRedacted(failure, sink, logger);
        Assert.Equal(0, checks.Calls);
        Assert.Equal(failLogger ? "LOGGING_FAILED" : "CHECKING", Assert.Single(sink.Attempts).Status);
        Assert.Empty(sink.Completed);
        Assert.Equal(1, logger.Calls);
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck", true)]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness", true)]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness", true)]
    [InlineData(KrptSystemHealthCheckHandler.Id, "krpt.healthcheck", false)]
    [InlineData(KrptSystemReadinessHandler.Id, "krpt.readiness", false)]
    [InlineData(KrptSystemLivenessHandler.Id, "krpt.liveness", false)]
    public async Task Cancellation_terminal_logger_or_sink_failure_is_sanitized_and_fails_closed(
        string triggerId, string eventPrefix, bool failLogger)
    {
        using var cancellation = new CancellationTokenSource();
        var checks = new SyntheticChecks
        {
            OnCheck = _ =>
            {
                cancellation.Cancel();
                throw new OperationCanceledException("PRIVATE_PROBE_SECRET", cancellation.Token);
            },
        };
        var logger = new SyntheticLogger
        {
            OnLog = call => { if (failLogger && call == 2) throw new IOException("PRIVATE_LOGGER_SECRET"); },
        };
        var sink = new SyntheticAuditSink
        {
            OnPublish = (audit, _) =>
            {
                if (!failLogger && audit.Status == "CANCELLED") throw new IOException("PRIVATE_SINK_SECRET");
                return Task.CompletedTask;
            },
        };
        var envelope = Envelope(triggerId);

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(triggerId, checks, sink, logger).HandleAsync(envelope, cancellation.Token));

        Assert.Equal("System health-check cancellation audit failed.", failure.Message);
        AssertPrivateFailureRedacted(failure, sink, logger);
        Assert.Equal(1, checks.Calls);
        Assert.Collection(sink.Attempts,
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.started", "CHECKING"),
            audit => AssertAudit(audit, envelope, $"{eventPrefix}.failed", failLogger ? "LOGGING_FAILED" : "CANCELLED"));
        Assert.Equal(failLogger ? 2 : 1, sink.Completed.Count);
        Assert.NotEqual(cancellation.Token, sink.Tokens[1]);
        Assert.True(sink.Tokens[1].CanBeCanceled);
        Assert.False(sink.Tokens[1].IsCancellationRequested);
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id)]
    [InlineData(KrptSystemReadinessHandler.Id)]
    [InlineData(KrptSystemLivenessHandler.Id)]
    public async Task Cancellation_terminal_sink_ignoring_token_has_bounded_wait(string triggerId)
    {
        using var cancellation = new CancellationTokenSource();
        var terminalRelease = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var checks = new SyntheticChecks
        {
            OnCheck = _ =>
            {
                cancellation.Cancel();
                return Task.CompletedTask;
            },
        };
        var sink = new SyntheticAuditSink
        {
            OnPublish = (audit, _) => audit.Status == "CANCELLED" ? terminalRelease.Task : Task.CompletedTask,
        };

        try
        {
            var operation = Handler(triggerId, checks, sink).HandleAsync(Envelope(triggerId), cancellation.Token);
            var failure = await Assert.ThrowsAsync<InvalidOperationException>(() => operation)
                .WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.Equal("System health-check cancellation audit failed.", failure.Message);
            Assert.Null(failure.InnerException);
            Assert.Equal("CHECKING", Assert.Single(sink.Completed).Status);
            Assert.Equal(2, sink.Attempts.Count);
            Assert.Equal("CANCELLED", sink.Attempts[^1].Status);
            Assert.NotEqual(cancellation.Token, sink.Tokens[1]);
            Assert.True(sink.Tokens[1].IsCancellationRequested);
        }
        finally
        {
            terminalRelease.TrySetResult();
        }
    }

    [Theory]
    [InlineData(KrptSystemHealthCheckHandler.Id, KrptSystemReadinessHandler.Id)]
    [InlineData(KrptSystemHealthCheckHandler.Id, KrptSystemLivenessHandler.Id)]
    [InlineData(KrptSystemReadinessHandler.Id, KrptSystemHealthCheckHandler.Id)]
    [InlineData(KrptSystemReadinessHandler.Id, KrptSystemLivenessHandler.Id)]
    [InlineData(KrptSystemLivenessHandler.Id, KrptSystemHealthCheckHandler.Id)]
    [InlineData(KrptSystemLivenessHandler.Id, KrptSystemReadinessHandler.Id)]
    public async Task Wrong_canonical_trigger_is_rejected_before_audit_or_checks(string handlerId, string envelopeId)
    {
        var checks = new SyntheticChecks();
        var sink = new SyntheticAuditSink();

        var failure = await Assert.ThrowsAsync<ArgumentException>(() =>
            Handler(handlerId, checks, sink).HandleAsync(Envelope(envelopeId)));

        Assert.Equal("envelope", failure.ParamName);
        Assert.Equal(0, checks.Calls);
        Assert.Empty(sink.Attempts);
        Assert.Empty(sink.Completed);
    }

    private static KrptEnvelope Envelope(string triggerId) =>
        KrptConformanceTests.EnvelopeFor(KrptConformanceTests.LoadRegistry().Get(triggerId), KrptExecutionMode.Validate) with
        {
            KrptId = "synthetic-host-boundary-message",
            CorrelationId = "synthetic-host-boundary-correlation",
            CausationId = "synthetic-host-boundary-cause",
            IdempotencyKey = "synthetic-host-boundary-idempotency",
        };

    private static IKrptTriggerHandler Handler(string triggerId, SyntheticChecks checks, SyntheticAuditSink sink,
        ILogger<KrptSystemHealthCheckHandler>? logger = null)
    {
        var health = new KrptSystemHealthCheckHandler(checks, sink, logger ?? NullLogger<KrptSystemHealthCheckHandler>.Instance);
        return triggerId switch
        {
            KrptSystemHealthCheckHandler.Id => health,
            KrptSystemReadinessHandler.Id => new KrptSystemReadinessHandler(health),
            KrptSystemLivenessHandler.Id => new KrptSystemLivenessHandler(health),
            _ => throw new ArgumentOutOfRangeException(nameof(triggerId)),
        };
    }

    private static void AssertAudit(KrptHealthCheckAudit audit, KrptEnvelope envelope, string eventType, string status)
    {
        Assert.Equal(eventType, audit.EventType);
        Assert.Equal(status, audit.Status);
        Assert.Equal(envelope.TriggerId, audit.TriggerId);
        Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
        Assert.Equal(envelope.CausationId, audit.CausationId);
    }

    private static void AssertPrivateFailureRedacted(Exception failure, SyntheticAuditSink sink, SyntheticLogger logger)
    {
        Assert.Null(failure.InnerException);
        Assert.Empty(failure.Data);
        Assert.DoesNotContain("PRIVATE_", failure.ToString());
        Assert.DoesNotContain("PRIVATE_", JsonSerializer.Serialize(sink.Attempts));
        Assert.All(logger.Messages, message => Assert.DoesNotContain("PRIVATE_", message));
    }

    private sealed class SyntheticLogger : ILogger<KrptSystemHealthCheckHandler>
    {
        public int Calls { get; private set; }
        public List<string> Messages { get; } = [];
        public Action<int> OnLog { get; init; } = _ => { };
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
            Func<TState, Exception?, string> formatter)
        {
            Calls++;
            Messages.Add(formatter(state, exception));
            Assert.Null(exception);
            OnLog(Calls);
        }
    }

    private sealed class SyntheticAuditSink : IKrptHealthCheckAuditSink
    {
        public List<KrptHealthCheckAudit> Attempts { get; } = [];
        public List<KrptHealthCheckAudit> Completed { get; } = [];
        public List<CancellationToken> Tokens { get; } = [];
        public Func<KrptHealthCheckAudit, CancellationToken, Task> OnPublish { get; init; } = (_, _) => Task.CompletedTask;

        public async Task PublishAsync(KrptHealthCheckAudit audit, CancellationToken ct)
        {
            Attempts.Add(audit);
            Tokens.Add(ct);
            await OnPublish(audit, ct);
            Completed.Add(audit);
        }
    }

    private sealed class SyntheticChecks : HealthCheckService
    {
        public int Calls { get; private set; }
        public CancellationToken ReceivedToken { get; private set; }
        public Func<CancellationToken, Task> OnCheck { get; init; } = _ => Task.CompletedTask;

        public override async Task<HealthReport> CheckHealthAsync(
            Func<HealthCheckRegistration, bool>? predicate, CancellationToken cancellationToken = default)
        {
            Calls++;
            ReceivedToken = cancellationToken;
            await OnCheck(cancellationToken);
            var registration = new HealthCheckRegistration("synthetic-ready-probe", _ => new SyntheticProbe(), null, ["ready"]);
            var entries = new Dictionary<string, HealthReportEntry>();
            if (predicate is null || predicate(registration))
                entries.Add(registration.Name, new HealthReportEntry(HealthStatus.Healthy, null, TimeSpan.Zero, null, null));
            return new HealthReport(entries, TimeSpan.Zero);
        }
    }

    private sealed class SyntheticProbe : IHealthCheck
    {
        public Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken cancellationToken = default) =>
            Task.FromResult(HealthCheckResult.Healthy());
    }
}