using System.Collections.Concurrent;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptConfigDriftResume20260914Tests
{
    [Theory]
    [InlineData("started")]
    [InlineData("completed")]
    [InlineData("refused")]
    public async Task Sink_json_exception_is_delivery_failure_not_invalid_configuration(string phase)
    {
        var envelope = Envelope();
        var sink = new RecordingSink(audit => audit.EventType.EndsWith("." + phase, StringComparison.Ordinal)
            ? Task.FromException(new JsonException("private-resume-fixture-detail")) : Task.CompletedTask);
        var evidence = Evidence(envelope, phase == "refused" ? "{" : "{}");

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptConfigDriftHandler(evidence, sink).HandleAsync(envelope));

        Assert.Equal("Configuration comparison audit delivery failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-resume-fixture-detail", error.ToString());
        Assert.Equal(1, sink.Events.Count(audit => audit.EventType.EndsWith("." + phase, StringComparison.Ordinal)));
        if (phase != "refused") Assert.DoesNotContain(sink.Events, audit => audit.Status == "MALFORMED_JSON");
    }

    [Fact]
    public async Task Completion_cancellation_never_returns_success_or_retries_completion()
    {
        var envelope = Envelope();
        using var cancellation = new CancellationTokenSource();
        var sink = new RecordingSink(audit =>
        {
            if (audit.EventType == "krpt.config.drift.completed") cancellation.Cancel();
            return Task.CompletedTask;
        });

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptConfigDriftHandler(Evidence(envelope), sink).HandleAsync(envelope, cancellation.Token));

        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Equal(new[] { "krpt.config.drift.started", "krpt.config.drift.completed", "krpt.config.drift.cancelled" },
            sink.Events.Select(audit => audit.EventType));
        Assert.All(sink.Events, audit => Assert.Equal(envelope.CausationId, audit.CausationId));
    }

    [Fact]
    public async Task Concurrent_supplied_comparisons_are_deterministic_but_do_not_deduplicate_audit()
    {
        var envelope = Envelope();
        var sink = new RecordingSink(async _ => await Task.Yield());
        var handler = new KrptConfigDriftHandler(Evidence(envelope), sink);
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [handler]);

        var results = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ => dispatcher.DispatchAsync(envelope)));

        Assert.All(results, result =>
        {
            Assert.True(result.Executed);
            Assert.Equal(results[0], result);
            using var detail = JsonDocument.Parse(result.Detail!);
            Assert.True(detail.RootElement.GetProperty("divergent").GetBoolean());
            Assert.False(detail.RootElement.GetProperty("trustedProductionDriftVerified").GetBoolean());
        });
        Assert.Equal(8, sink.Events.Count(audit => audit.EventType == "krpt.config.drift.started"));
        Assert.Equal(8, sink.Events.Count(audit => audit.EventType == "krpt.config.drift.completed"));
    }

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptConfigDriftHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "resume-drift-tenant", EntityId = "resume-drift-config",
        CausationId = "7ef3cbf6-a561-4b71-8f26-88d9713e4ddc",
        EvidenceReferences = ["resume-baseline", "resume-observed"],
    };

    private static KrptConfigDriftEvidence Evidence(KrptEnvelope envelope, string baseline = "{}") => new(
        envelope.CorrelationId, envelope.KrptId, envelope.CausationId,
        new(baseline, "resume-baseline", "supplied-baseline", envelope.OrganizationId!, envelope.EntityId!,
            envelope.CreatedAt.AddMinutes(-2)),
        new("{\"enabled\":true}", "resume-observed", "supplied-observed", envelope.OrganizationId!, envelope.EntityId!,
            envelope.CreatedAt.AddMinutes(-1)));

    private sealed class RecordingSink(Func<KrptConfigDriftAudit, Task> onPublish) : IKrptConfigDriftAuditSink
    {
        public ConcurrentQueue<KrptConfigDriftAudit> Events { get; } = new();

        public Task PublishAsync(KrptConfigDriftAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Enqueue(audit);
            return onPublish(audit);
        }
    }
}