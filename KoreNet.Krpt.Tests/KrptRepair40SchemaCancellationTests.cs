using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40SchemaCancellationTests
{
    private const string Secret = "private-audit-sink-secret";
    private const string Catalog = """
        {"schemaVersion":"1","domains":[{"id":"SYSTEM","triggers":[
          {"id":"KRPT.SCHEMA.VALIDATION","kind":"POLICY"}
        ]}]}
        """;

    [Theory]
    [InlineData("VALIDATING")]
    [InlineData("PARSER_ACCEPTED")]
    public async Task Caller_cancellation_replaces_secret_bearing_sink_exception(string cancelAt)
    {
        Assert.Equal(1, KrptTriggerRegistry.Load(Catalog).Count);
        using var caller = new CancellationTokenSource();
        var raw = new OperationCanceledException(Secret, new IOException(Secret), CancellationToken.None);
        var sink = new AuditSink((audit, _) =>
        {
            if (audit.Status == cancelAt)
            {
                caller.Cancel();
                throw raw;
            }
            return Task.CompletedTask;
        });
        var logger = new RecordingLogger();
        var envelope = Envelope();
        var handler = new KrptSchemaValidationHandler(new(Catalog), sink, logger);

        var error = await Assert.ThrowsAsync<OperationCanceledException>(
            () => handler.HandleAsync(envelope, caller.Token));

        Assert.NotSame(raw, error);
        Assert.Equal(caller.Token, error.CancellationToken);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain(Secret, error.ToString() + string.Join("", logger.Messages) +
            JsonSerializer.Serialize(sink.Events));
        Assert.Equal(cancelAt == "VALIDATING"
            ? new[] { "VALIDATING", "CANCELLED" }
            : new[] { "VALIDATING", "PARSER_ACCEPTED", "CANCELLED" },
            sink.Events.Select(audit => audit.Status));
        var terminal = sink.Events[^1];
        Assert.Equal("krpt.schema.validation.failed", terminal.EventType);
        Assert.Equal(KrptSeverity.High, terminal.Severity);
        Assert.Equal(envelope.CorrelationId, terminal.CorrelationId);
        Assert.Equal(envelope.CausationId, terminal.CausationId);
        Assert.NotEqual(caller.Token, sink.Tokens[^1]);
        Assert.True(sink.Tokens[^1].CanBeCanceled);
        Assert.False(sink.Tokens[^1].IsCancellationRequested);
    }

    [Fact]
    public async Task Independent_terminal_sink_cancellation_remains_sanitized_audit_failure()
    {
        using var caller = new CancellationTokenSource();
        var sink = new AuditSink((audit, _) =>
        {
            if (audit.Status == "VALIDATING") caller.Cancel();
            throw new OperationCanceledException(Secret, new IOException(Secret), caller.Token);
        });
        var logger = new RecordingLogger();
        var handler = new KrptSchemaValidationHandler(new(Catalog), sink, logger);

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => handler.HandleAsync(Envelope(), caller.Token));

        Assert.Equal("Schema validation audit delivery failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain(Secret, error.ToString() + string.Join("", logger.Messages));
        Assert.Equal(new[] { "VALIDATING", "CANCELLED" }, sink.Events.Select(audit => audit.Status));
        Assert.NotEqual(caller.Token, sink.Tokens[^1]);
        Assert.False(sink.Tokens[^1].IsCancellationRequested);
        Assert.Contains(logger.Messages, message => message.Contains("AUDIT_UNAVAILABLE", StringComparison.Ordinal));
    }

    [Fact]
    public async Task Noncooperative_terminal_sink_is_bounded_by_independent_audit_timeout()
    {
        using var caller = new CancellationTokenSource();
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink((audit, _) =>
        {
            if (audit.Status == "VALIDATING")
            {
                caller.Cancel();
                throw new OperationCanceledException(Secret, new IOException(Secret), caller.Token);
            }
            return pending.Task;
        });
        var logger = new RecordingLogger();
        var handler = new KrptSchemaValidationHandler(new(Catalog), sink, logger);

        try
        {
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(
                () => handler.HandleAsync(Envelope(), caller.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));

            Assert.Equal(new[] { "VALIDATING", "CANCELLED" }, sink.Events.Select(audit => audit.Status));
            Assert.NotEqual(caller.Token, sink.Tokens[^1]);
            Assert.True(sink.Tokens[^1].IsCancellationRequested);
            Assert.Equal(caller.Token, error.CancellationToken);
            Assert.Null(error.InnerException);
            Assert.DoesNotContain(Secret, error.ToString() + string.Join("", logger.Messages));
        }
        finally
        {
            pending.TrySetResult(true);
        }
    }

    [Theory]
    [InlineData("VALIDATING")]
    [InlineData("PARSER_ACCEPTED")]
    public async Task Uncooperative_normal_sink_is_bounded_by_caller_cancellation(string status)
    {
        using var caller = new CancellationTokenSource();
        var entered = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink((audit, _) =>
        {
            if (audit.Status != status) return Task.CompletedTask;
            entered.TrySetResult(true);
            return pending.Task;
        });
        var operation = new KrptSchemaValidationHandler(new(Catalog), sink, new RecordingLogger())
            .HandleAsync(Envelope(), caller.Token);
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

    [Theory]
    [InlineData(1, false)]
    [InlineData(2, false)]
    [InlineData(1, true)]
    public async Task Logger_failure_attempts_redacted_failure_audit_before_sanitized_throw(int failOnCall, bool sinkFails)
    {
        var calls = 0;
        var logger = new RecordingLogger
        {
            OnLog = () =>
            {
                if (++calls >= failOnCall) throw new IOException(Secret, new Exception(Secret));
            },
        };
        var sink = new AuditSink((_, _) => sinkFails
            ? Task.FromException(new IOException(Secret, new Exception(Secret))) : Task.CompletedTask);
        var envelope = Envelope();
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptSchemaValidationHandler(new(Catalog), sink, logger).HandleAsync(envelope));
        Assert.Null(error.InnerException);
        Assert.DoesNotContain(Secret, error.ToString() + JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Messages));
        Assert.Equal(failOnCall, sink.Events.Count);
        var failure = sink.Events[^1];
        Assert.Equal("LOGGING_FAILED", failure.Status);
        Assert.Equal("krpt.schema.validation.failed", failure.EventType);
        Assert.Equal(KrptSeverity.High, failure.Severity);
        Assert.Equal(envelope.CorrelationId, failure.CorrelationId);
        Assert.Equal(envelope.CausationId, failure.CausationId);
        Assert.DoesNotContain(sink.Events, audit => audit.Status == "PARSER_ACCEPTED");
    }

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptSchemaValidationHandler.Id),
        KrptExecutionMode.Validate) with { CausationId = "repair40-schema-cancellation" };

    private sealed class AuditSink(
        Func<KrptSchemaValidationAudit, CancellationToken, Task> publish) : IKrptSchemaValidationAuditSink
    {
        public List<KrptSchemaValidationAudit> Events { get; } = [];
        public List<CancellationToken> Tokens { get; } = [];

        public Task PublishAsync(KrptSchemaValidationAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            Tokens.Add(ct);
            return publish(audit, ct);
        }
    }

    private sealed class RecordingLogger : ILogger<KrptSchemaValidationHandler>
    {
        public List<string> Messages { get; } = [];
        public Action? OnLog { get; init; }
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter)
        {
            OnLog?.Invoke();
            Messages.Add(formatter(state, exception) + exception);
        }
    }
}