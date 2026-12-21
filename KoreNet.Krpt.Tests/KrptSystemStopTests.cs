using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemStopTests
{
    [Fact]
    public async Task Signal_records_stopping_but_never_claims_completed_shutdown()
    {
        var evidence = Evidence();
        var sink = new AuditSink();
        var result = await Handler(evidence, sink).HandleAsync(evidence);
        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal("Stopping", detail.RootElement.GetProperty("state").GetString());
        Assert.Equal(JsonValueKind.Null, detail.RootElement.GetProperty("shutdownCompleted").ValueKind);
        Assert.False(detail.RootElement.GetProperty("shutdownInitiatedByHandler").GetBoolean());
        var audit = Assert.Single(sink.Events);
        Assert.Equal("HOST_STOPPING_OBSERVED", audit.Status);
        Assert.Equal(evidence.CorrelationId, audit.CorrelationId);
        Assert.Equal(evidence.SourceEventId, audit.CausationId);
    }

    [Theory]
    [InlineData("signal")]
    [InlineData("tenant")]
    [InlineData("entity")]
    [InlineData("source")]
    [InlineData("event")]
    [InlineData("correlation")]
    [InlineData("causation")]
    [InlineData("mode")]
    [InlineData("stopped")]
    [InlineData("evidence")]
    [InlineData("stale")]
    [InlineData("future")]
    [InlineData("version")]
    [InlineData("authorization")]
    [InlineData("null-policy")]
    [InlineData("null-external")]
    public async Task Historical_or_unbound_assertions_are_not_stop_evidence(string mutation)
    {
        var evidence = Evidence();
        var incoming = mutation switch
        {
            "tenant" => evidence with { OrganizationId = "other" },
            "entity" => evidence with { EntityId = "other" },
            "source" => evidence with { SourceSystem = "caller" },
            "event" => evidence with { SourceEventId = "other" },
            "correlation" => evidence with { CorrelationId = "other" },
            "causation" => evidence with { CausationId = null },
            "mode" => evidence with { ExecutionMode = KrptExecutionMode.Validate },
            "stopped" => evidence with { CurrentState = "Stopped" },
            "evidence" => evidence with { EvidenceReferences = [] },
            "version" => evidence with { Version = "2.0.0" },
            "authorization" => evidence with { Authorization = KrptAuthorization.None },
            "null-policy" => evidence with { PolicyReferences = null! },
            "null-external" => evidence with { ExternalSystemReferences = null! },
            _ => evidence,
        };
        var clock = new Clock(evidence.CreatedAt.AddSeconds(mutation == "stale" ? 31 : mutation == "future" ? -1 : 1));
        var sink = new AuditSink();
        var handler = new KrptSystemStopHandler(evidence, () => mutation != "signal", sink,
            NullLogger<KrptSystemStopHandler>.Instance, TimeSpan.FromSeconds(30), clock);
        var result = await handler.HandleAsync(incoming);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.False(result.Executed);
        Assert.Equal(evidence.CorrelationId, result.CorrelationId);
        Assert.Equal("HOST_STOP_EVIDENCE_MISMATCH", Assert.Single(sink.Events).Status);
    }

    [Fact]
    public async Task Transport_failure_does_not_become_success()
    {
        var evidence = Evidence();
        var sink = new AuditSink { Fail = true };
        await Assert.ThrowsAsync<IOException>(() => Handler(evidence, sink).HandleAsync(evidence));
    }

    [Fact]
    public async Task Cancellation_prevents_observation()
    {
        var evidence = Evidence();
        var sink = new AuditSink();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Handler(evidence, sink)
            .HandleAsync(evidence, new CancellationToken(true)));
        Assert.Empty(sink.Events);
    }

    private static KrptSystemStopHandler Handler(KrptEnvelope evidence, AuditSink sink) =>
        new(evidence, () => true, sink, NullLogger<KrptSystemStopHandler>.Instance,
            TimeSpan.FromSeconds(30), new Clock(evidence.CreatedAt.AddSeconds(1)));

    private static KrptEnvelope Evidence() => new()
    {
        TriggerId = KrptSystemStopHandler.Id, Domain = "SYSTEM", Kind = KrptKind.Event, Version = "1.0.0",
        Risk = KrptRisk.Low, Authorization = KrptAuthorization.Service, ExecutionMode = KrptExecutionMode.Observe,
        Boundary = KrptBoundary.InternalTruth, AuditClassification = "OPERATIONAL", DataClassification = "INTERNAL",
        KrptId = "fixture-stop", CorrelationId = "fixture-correlation", CausationId = "fixture-signal",
        IdempotencyKey = "fixture-signal", SourceEventId = "fixture-signal", SourceSystem = KrptSystemStopHandler.Source,
        ActorId = "fixture-service", OrganizationId = "fixture-tenant", EntityId = "fixture-process", EntityType = "HostProcess",
        CurrentState = "Stopping", EvidenceReferences = ["host-lifetime:ApplicationStopping:fixture-signal"],
        CreatedAt = new DateTimeOffset(2026, 9, 14, 0, 0, 0, TimeSpan.Zero),
    };

    private sealed class Clock(DateTimeOffset now) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => now;
    }

    private sealed class AuditSink : IKrptSystemStopAuditSink
    {
        public List<KrptSystemStopAudit> Events { get; } = [];
        public bool Fail { get; init; }
        public Task PublishAsync(KrptSystemStopAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return Fail ? Task.FromException(new IOException("isolated audit failure")) : Task.CompletedTask;
        }
    }
}