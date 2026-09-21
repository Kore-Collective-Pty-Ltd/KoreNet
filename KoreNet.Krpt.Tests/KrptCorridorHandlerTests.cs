using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptCorridorHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "korenet-corridor-registry-0";
    private const string CorridorRef = "corridor-za-gb-zar-gbp-0f3c9a71";

    private sealed class Sink : IKrptCorridorAuditSink
    {
        public List<KrptCorridorAudit> Events { get; } = [];
        public Func<KrptCorridorAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptCorridorAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryCorridorTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("CORRIDOR"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptCorridorHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptCorridorHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptCorridorHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-corridor-0001",
        CausationId = "cause-corridor-0001",
        IdempotencyKey = "idem-corridor-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = CorridorRef,
        ExternalSystemReferences = [CorridorRef, "pilot-cohort-3"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_corridor_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("CORRIDOR").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptCorridorHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryCorridorTrigger))]
    public async Task A_sourced_corridor_event_is_recorded_and_nothing_is_opened(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("CORRIDOR_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "corridorOpenedByHandler", "corridorSuspendedByHandler",
            "participantAdmittedByHandler", "participantVerified", "routeVerified", "liquidityVerified",
            "reconciled", "financialStateChanged", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.Single(sink.Events);
        Assert.EndsWith(".completed", sink.Events[0].EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The catalog declares PILOT_START as CONTROLLED_EXECUTION, LIVE as LIVE_EXECUTION and
    /// PILOT_PAUSE/SUSPEND as EMERGENCY_STOP. A handler here opens and closes nothing, so the mode
    /// its own trigger declares is exactly the one it must refuse.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryCorridorTrigger))]
    public async Task The_declared_execution_mode_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in new[] { KrptExecutionMode.ControlledExecution, KrptExecutionMode.LiveExecution,
            KrptExecutionMode.EmergencyStop, KrptExecutionMode.Reconcile, KrptExecutionMode.Observe })
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData("", "", "CORRIDOR_REFERENCE_MISSING")]
    [InlineData(CorridorRef, "", "TENANT_MISSING")]
    public async Task Unattributable_corridor_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCorridorLiveHandler.Id, out var spec));
        var sink = new Sink();
        var envelope = Envelope(spec) with
        {
            EntityId = entityId,
            OrganizationId = string.IsNullOrEmpty(entityId) ? Tenant : tenant,
        };

        var result = await Handler(KrptCorridorLiveHandler.Id, registry, sink).HandleAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>An unsourced corridor claim cannot be told apart from one this process invented.</summary>
    [Fact]
    public async Task A_corridor_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCorridorParticipantAddHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptCorridorParticipantAddHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryCorridorTrigger))]
    public async Task The_raw_corridor_reference_never_reaches_an_audit_or_a_result(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.DoesNotContain(CorridorRef, result.Detail!, StringComparison.Ordinal);
        Assert.DoesNotContain(CorridorRef, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(CorridorRef), result.Detail!, StringComparison.Ordinal);
    }

    /// <summary>
    /// LIQUIDITY_CHECK reads as an assertion that KoreNet measured a corridor. It did not, and this
    /// is the guard that stops a reported figure being republished as KoreNet's own finding.
    /// </summary>
    [Theory]
    [InlineData("{\"availableLiquidity\":\"reported\"}", "availableLiquidity")]
    [InlineData("{\"corridorLimit\":\"reported\"}", "corridorLimit")]
    [InlineData("{\"exposure\":\"reported\"}", "exposure")]
    public void A_payload_naming_an_unmeasured_corridor_figure_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptCorridorHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptCorridorLiquidityCheckHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"buffer\":12}")]
    [InlineData("{\"nested\":{\"value\":0.5}}")]
    [InlineData("[{\"value\":7}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptCorridorHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptCorridorLiquidityCheckHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_corridor_reference_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCorridorCreateHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptCorridorHandlerBase.AssertNoRawSubject($"{{\"corridor\":\"{CorridorRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCorridorSuspendHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptCorridorSuspendHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptCorridorLiveHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCorridorReconcileHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptCorridorReconcileHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
