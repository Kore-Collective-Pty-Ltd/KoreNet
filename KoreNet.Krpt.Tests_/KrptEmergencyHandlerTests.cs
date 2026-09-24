using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptEmergencyHandlerTests
{
    private const string Tenant = "0f3d9c11-6a2b-4e57-8d90-1c4b7e2a5f36";
    private const string Actor = "sentinel.admin@korenet.cloud";
    private const string Source = "koreops-pnr-control-plane";
    private const string PauseRef = "pause-2026-09-15T04:11:02Z-global-0001";

    private sealed class Sink : IKrptEmergencyAuditSink
    {
        public List<KrptEmergencyAudit> Events { get; } = [];
        public Func<KrptEmergencyAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptEmergencyAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryEmergencyTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("EMERGENCY"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    /// <summary>
    /// Every mode that would make this handler do something, crossed with every trigger. The
    /// catalog declares EMERGENCY_STOP for all nine, so that mode is the one that matters most:
    /// honouring the declared mode is exactly how an observer becomes a kill switch.
    /// </summary>
    public static TheoryData<string, KrptExecutionMode> EveryTriggerInEveryActuatingMode()
    {
        var data = new TheoryData<string, KrptExecutionMode>();
        foreach (var spec in Registry().InDomain("EMERGENCY"))
        {
            foreach (var mode in new[]
                     {
                         KrptExecutionMode.EmergencyStop,
                         KrptExecutionMode.ControlledExecution,
                         KrptExecutionMode.ApprovalRequired,
                         KrptExecutionMode.LiveExecution,
                         KrptExecutionMode.Propose,
                         KrptExecutionMode.Reconcile,
                         KrptExecutionMode.Mirror,
                     })
            {
                data.Add(spec.Id, mode);
            }
        }

        return data;
    }

    private static KrptEmergencyHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptEmergencyHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptEmergencyHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-emergency-0001",
        CausationId = "cause-emergency-0001",
        IdempotencyKey = "idem-emergency-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        ActorId = Actor,
        SourceSystem = Source,
        EntityId = PauseRef,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_emergency_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("EMERGENCY").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptEmergencyHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryEmergencyTrigger))]
    public async Task A_well_formed_pause_observation_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("EMERGENCY_PAUSE_OBSERVED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(Actor, audit.ActorId);
        Assert.Equal(PauseRef, audit.PauseReference);
    }

    /// <summary>
    /// The domain is OPERATOR-authorized, so nothing upstream stops a caller reaching these. The
    /// only thing between a pause observation and a platform-wide outage is that this handler
    /// records rather than acts, and says so in terms a consumer cannot misread.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryEmergencyTrigger))]
    public async Task No_handler_claims_it_paused_anything(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.Contains("\"pauseAppliedByHandler\":false", result.Detail);
        Assert.Contains("\"killSwitchArmedByHandler\":false", result.Detail);
        Assert.Contains("\"financialStateChanged\":false", result.Detail);
        Assert.Contains("\"externalAuthorityVerified\":false", result.Detail);
        foreach (var property in JsonDocument.Parse(result.Detail!).RootElement.EnumerateObject())
        {
            // A number here would be a quantity the handler did not measure - accounts paused,
            // seconds held, corridors stopped. It observes; it counts nothing.
            Assert.NotEqual(JsonValueKind.Number, property.Value.ValueKind);
        }
    }

    [Theory]
    [MemberData(nameof(EveryEmergencyTrigger))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { AuditClassification = "OPERATIONAL" });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryEmergencyTrigger))]
    public async Task Observe_mode_resolves_the_handler_but_does_not_run_it(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { ExecutionMode = KrptExecutionMode.Observe });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryTriggerInEveryActuatingMode))]
    public async Task An_actuating_mode_including_the_declared_one_is_not_authorized(
        string triggerId, KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(triggerId);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(spec) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
        // The refusal holds for the mode the catalog itself declares, which is the whole point.
        Assert.Equal(KrptExecutionMode.EmergencyStop, spec.Mode);
    }

    [Theory]
    [InlineData(null, Tenant, Actor, Source, "PAUSE_REFERENCE_MISSING")]
    [InlineData(PauseRef, null, Actor, Source, "TENANT_MISSING")]
    [InlineData(PauseRef, Tenant, null, Source, "ACTOR_MISSING")]
    [InlineData(PauseRef, Tenant, Actor, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unattributable_observation_is_refused_and_still_audited(
        string? reference, string? tenant, string? actor, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptEmergencyGlobalPauseHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec) with
        {
            EntityId = reference,
            OrganizationId = tenant,
            ActorId = actor,
            SourceSystem = source,
        });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptEmergencySettlementPauseHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec))
                .WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.Equal("Emergency audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_emergency_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("EMERGENCY"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var ungated = registry.InDomain("EMERGENCY").Where(s => !s.IsGated).ToArray();
        // The domain is OPERATOR-authorized with no external-authority requirement, so nothing
        // here is gated. Asserting non-empty keeps this test from passing by iterating nothing if
        // the catalog later raises the authorization tier.
        Assert.NotEmpty(ungated);

        foreach (var spec in ungated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }
}
