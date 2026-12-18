using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemEmergencyStopHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string StopRef = "EMERGENCY-STOP-2026-09-14-0001";
    private const string Actor = "sentinel-admin-0001";

    private sealed class Sink : IKrptSystemEmergencyStopAuditSink
    {
        public List<KrptSystemEmergencyStopAudit> Events { get; } = [];
        public Func<KrptSystemEmergencyStopAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptSystemEmergencyStopAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-system-emergency-stop-0001",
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
        EntityId = StopRef,
        CurrentState = "RUNNING",
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void The_trigger_stays_critical_and_human_approval_gated()
    {
        var spec = Registry().Get(KrptSystemEmergencyStopHandler.Id);

        Assert.Equal(KrptRisk.Critical, spec.Risk);
        Assert.Equal(KrptAuthorization.HumanApproval, spec.Authorization);
        Assert.Equal(KrptExecutionMode.EmergencyStop, spec.Mode);
        Assert.True(spec.IsGated);
    }

    [Fact]
    public async Task A_well_formed_observation_is_recorded()
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemEmergencyStopHandler(registry, sink)
            .HandleAsync(Envelope(registry.Get(KrptSystemEmergencyStopHandler.Id)));

        Assert.True(result.Executed);
        Assert.Equal("EMERGENCY_STOP_OBSERVED", Assert.Single(sink.Events).Status);
    }

    /// <summary>
    /// Arming the kill switch belongs behind the runbook gate. The handler must never present
    /// itself as having done it, whatever mode the caller asks for.
    /// </summary>
    [Fact]
    public async Task The_handler_never_arms_the_kill_switch()
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemEmergencyStopHandler(registry, sink)
            .HandleAsync(Envelope(registry.Get(KrptSystemEmergencyStopHandler.Id)));

        Assert.Contains("\"killSwitchArmedByHandler\":false", result.Detail);
        Assert.Contains("\"financialStateChanged\":false", result.Detail);
        Assert.Contains("\"externalAuthorityVerified\":false", result.Detail);
    }

    [Theory]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.Propose)]
    public async Task The_declared_execution_mode_cannot_make_this_an_actuator(KrptExecutionMode mode)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemEmergencyStopHandler(registry, sink).HandleAsync(
            Envelope(registry.Get(KrptSystemEmergencyStopHandler.Id)) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal("EXECUTION_NOT_PERFORMED_BY_HANDLER", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task Observe_mode_resolves_the_handler_but_does_not_run_it()
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemEmergencyStopHandler(registry, sink).HandleAsync(
            Envelope(registry.Get(KrptSystemEmergencyStopHandler.Id)) with
            {
                ExecutionMode = KrptExecutionMode.Observe,
            });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData(null, Tenant, Actor, "STOP_REFERENCE_MISSING")]
    [InlineData(StopRef, null, Actor, "TENANT_MISSING")]
    [InlineData(StopRef, Tenant, null, "ACTOR_MISSING")]
    public async Task An_unattributable_stop_is_refused_and_still_audited(
        string? stopRef, string? tenant, string? actor, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptSystemEmergencyStopHandler.Id);
        var sink = new Sink();

        var result = await new KrptSystemEmergencyStopHandler(registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = stopRef, OrganizationId = tenant, ActorId = actor });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller()
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemEmergencyStopHandler(registry, sink).HandleAsync(
            Envelope(registry.Get(KrptSystemEmergencyStopHandler.Id)) with { Risk = KrptRisk.Low });

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => new KrptSystemEmergencyStopHandler(registry, sink)
                .HandleAsync(Envelope(registry.Get(KrptSystemEmergencyStopHandler.Id))));

        Assert.Equal("Emergency stop audit delivery unconfirmed.", error.Message);
    }

    /// <summary>
    /// The dispatcher must refuse a CRITICAL + HUMAN_APPROVAL trigger with no approval gate
    /// configured, so the handler is unreachable on an unapproved path.
    /// </summary>
    [Fact]
    public async Task The_dispatcher_refuses_this_trigger_without_an_approval_gate()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        dispatcher.Register(new KrptSystemEmergencyStopHandler(registry, sink));

        var result = await dispatcher.DispatchAsync(
            Envelope(registry.Get(KrptSystemEmergencyStopHandler.Id)));

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Empty(sink.Events);
    }
}
