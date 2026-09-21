using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40DriftTests
{
    [Theory]
    [InlineData("before-start")]
    [InlineData("started")]
    [InlineData("refused")]
    [InlineData("completed")]
    public async Task Cancellation_waits_for_terminal_acknowledgement_using_an_independent_token(string cancelPhase)
    {
        var envelope = Envelope();
        using var request = new CancellationTokenSource();
        var entered = new TaskCompletionSource<CancellationToken>(TaskCreationOptions.RunContinuationsAsynchronously);
        var acknowledged = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink((audit, token) =>
        {
            if (audit.EventType == "krpt.config.drift.cancelled")
            {
                entered.TrySetResult(token);
                return acknowledged.Task;
            }
            if (audit.EventType == "krpt.config.drift." + cancelPhase)
                request.Cancel();
            return Task.CompletedTask;
        });
        if (cancelPhase == "before-start") request.Cancel();
        var handler = new KrptConfigDriftHandler(Evidence(envelope, cancelPhase == "refused" ? "{" : "{}"), sink);
        var operation = handler.HandleAsync(envelope, request.Token);
        try
        {
            var terminalToken = await entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            Assert.True(request.IsCancellationRequested);
            Assert.True(terminalToken.CanBeCanceled);
            Assert.False(terminalToken.IsCancellationRequested);
            Assert.NotEqual(request.Token, terminalToken);
            Assert.False(operation.IsCompleted);
            acknowledged.SetResult();
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation)
                .WaitAsync(KrptTestTimeouts.HarnessGuard);
            Assert.Equal(request.Token, error.CancellationToken);
            var terminal = Assert.Single(sink.Events.Where(audit => audit.EventType == "krpt.config.drift.cancelled"));
            Assert.Same(terminal, sink.Events[^1]);
            Assert.Equal("CANCELLED", terminal.Status);
            Assert.Equal(envelope.CorrelationId, terminal.CorrelationId);
            Assert.Equal(envelope.CausationId, terminal.CausationId);
            Assert.Equal(KrptConfigDriftHandler.Id, terminal.TriggerId);
            Assert.Equal(TimeSpan.Zero, terminal.TimestampUtc.Offset);
            if (cancelPhase != "completed")
                Assert.DoesNotContain(sink.Events, audit => audit.EventType == "krpt.config.drift.completed");
        }
        finally
        {
            acknowledged.TrySetResult();
        }
    }

    [Fact]
    public async Task Uncooperative_terminal_sink_is_bounded_and_timeout_preserves_request_token()
    {
        var envelope = Envelope();
        using var request = new CancellationTokenSource();
        request.Cancel();
        var pending = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var terminalToken = CancellationToken.None;
        var sink = new AuditSink((audit, token) =>
        {
            terminalToken = token;
            return pending.Task;
        });
        try
        {
            var operation = new KrptConfigDriftHandler(Evidence(envelope), sink).HandleAsync(envelope, request.Token);
            Assert.True(terminalToken.CanBeCanceled);
            Assert.NotEqual(request.Token, terminalToken);
            Assert.False(terminalToken.IsCancellationRequested);
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation)
                .WaitAsync(KrptTestTimeouts.HarnessGuard);
            Assert.True(terminalToken.IsCancellationRequested);
            Assert.False(pending.Task.IsCompleted);
            Assert.Equal(request.Token, error.CancellationToken);
            Assert.Equal("Configuration comparison cancellation audit delivery timed out.", error.Message);
            Assert.Null(error.InnerException);
            Assert.Equal("krpt.config.drift.cancelled", Assert.Single(sink.Events).EventType);
        }
        finally
        {
            pending.TrySetResult();
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Terminal_delivery_failure_is_sanitized_and_cannot_be_reported_as_success(bool sinkCancellation)
    {
        var envelope = Envelope();
        using var request = new CancellationTokenSource();
        request.Cancel();
        var terminalToken = CancellationToken.None;
        var terminalTokenWasCancelled = true;
        var sink = new AuditSink((audit, token) =>
        {
            terminalToken = token;
            terminalTokenWasCancelled = token.IsCancellationRequested;
            return Task.FromException(sinkCancellation
                ? new OperationCanceledException("private-secret-sink-error")
                : new IOException("private-secret-sink-error"));
        });
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptConfigDriftHandler(Evidence(envelope), sink).HandleAsync(envelope, request.Token))
            .WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.True(terminalToken.CanBeCanceled);
        Assert.False(terminalTokenWasCancelled);
        Assert.NotEqual(request.Token, terminalToken);
        Assert.Equal("Configuration comparison audit delivery failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-secret", error.ToString());
        Assert.Equal("krpt.config.drift.cancelled", Assert.Single(sink.Events).EventType);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Precancelled_invalid_context_still_emits_only_redacted_terminal_metadata(bool nullEnvelope)
    {
        var envelope = Envelope() with
        {
            CorrelationId = "private-secret\n",
            CausationId = "private-secret\r",
            ActorId = "private-secret-actor",
            SourceSystem = "private-secret-source",
        };
        using var request = new CancellationTokenSource();
        request.Cancel();
        var sink = new AuditSink((audit, token) => Task.CompletedTask);
        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptConfigDriftHandler(Evidence(envelope, "{\"private-secret\":1}"), sink)
                .HandleAsync(nullEnvelope ? null! : envelope, request.Token))
            .WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.Equal(request.Token, error.CancellationToken);
        var terminal = Assert.Single(sink.Events);
        Assert.Equal("krpt.config.drift.cancelled", terminal.EventType);
        Assert.Null(terminal.CorrelationId);
        Assert.Null(terminal.CausationId);
        Assert.DoesNotContain("private-secret", JsonSerializer.Serialize(sink.Events));
    }

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptConfigDriftHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "tenant-one",
        EntityId = "configuration-one",
        CausationId = "058f7482-69ca-40b1-8f97-98b18f34fbb5",
        EvidenceReferences = ["baseline-one", "observed-one"],
    };

    private static KrptConfigDriftEvidence Evidence(KrptEnvelope envelope, string baseline = "{}") => new(
        envelope.CorrelationId, envelope.KrptId, envelope.CausationId,
        new(baseline, "baseline-one", "supplied-baseline", envelope.OrganizationId!, envelope.EntityId!, envelope.CreatedAt.AddMinutes(-2)),
        new("{}", "observed-one", "supplied-observation", envelope.OrganizationId!, envelope.EntityId!, envelope.CreatedAt.AddMinutes(-1)));

    private sealed class AuditSink(Func<KrptConfigDriftAudit, CancellationToken, Task> publish) : IKrptConfigDriftAuditSink
    {
        public List<KrptConfigDriftAudit> Events { get; } = [];

        public Task PublishAsync(KrptConfigDriftAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return publish(audit, ct);
        }
    }
}