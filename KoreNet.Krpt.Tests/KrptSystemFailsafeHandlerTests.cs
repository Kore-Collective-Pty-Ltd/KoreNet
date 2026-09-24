using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemFailsafeHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Failsafe = "FAILSAFE-SETTLEMENT-DEGRADE-0001";

    private sealed class Sink : IKrptSystemFailsafeAuditSink
    {
        public List<KrptSystemFailsafeAudit> Events { get; } = [];
        public Func<KrptSystemFailsafeAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptSystemFailsafeAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-system-failsafe-0001",
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-failsafe-0001",
        CausationId = "cause-failsafe-0001",
        IdempotencyKey = "idem-failsafe-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        EntityId = Failsafe,
        CurrentState = "NORMAL",
        RequestedState = "FAILSAFE",
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public async Task A_well_formed_engagement_observation_is_recorded()
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemFailsafeHandler(registry, sink)
            .HandleAsync(Envelope(registry.Get(KrptSystemFailsafeHandler.Id)));

        Assert.True(result.Executed);
        Assert.Equal("FAILSAFE_ENGAGEMENT_OBSERVED", Assert.Single(sink.Events).Status);
    }

    /// <summary>
    /// The catalog declares CONTROLLED_EXECUTION. Honouring that would make the handler an
    /// actuator; no KRPT handler in this repo actuates, and engaging a failsafe belongs behind
    /// the runbook gate.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Reconcile)]
    public async Task No_execution_mode_lets_the_handler_engage_a_failsafe(KrptExecutionMode mode)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemFailsafeHandler(registry, sink)
            .HandleAsync(Envelope(registry.Get(KrptSystemFailsafeHandler.Id)) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal("EXECUTION_NOT_PERFORMED_BY_HANDLER", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_accepted_observation_never_claims_to_have_engaged_anything()
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemFailsafeHandler(registry, sink)
            .HandleAsync(Envelope(registry.Get(KrptSystemFailsafeHandler.Id)));

        Assert.Contains("\"failsafeEngagedByHandler\":false", result.Detail);
        Assert.Contains("\"financialStateChanged\":false", result.Detail);
        Assert.Contains("\"externalAuthorityVerified\":false", result.Detail);
    }

    [Theory]
    [InlineData(null, Tenant, "NORMAL", "FAILSAFE_REFERENCE_MISSING")]
    [InlineData(Failsafe, null, "NORMAL", "TENANT_MISSING")]
    [InlineData(Failsafe, Tenant, null, "CURRENT_STATE_MISSING")]
    public async Task An_observation_asserting_nothing_is_refused_and_still_audited(
        string? entityId, string? tenant, string? currentState, string expected)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemFailsafeHandler(registry, sink).HandleAsync(
            Envelope(registry.Get(KrptSystemFailsafeHandler.Id)) with
            {
                EntityId = entityId, OrganizationId = tenant, CurrentState = currentState,
            });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller()
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await new KrptSystemFailsafeHandler(registry, sink).HandleAsync(
            Envelope(registry.Get(KrptSystemFailsafeHandler.Id)) with { Risk = KrptRisk.Low });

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
            () => new KrptSystemFailsafeHandler(registry, sink)
                .HandleAsync(Envelope(registry.Get(KrptSystemFailsafeHandler.Id))));

        Assert.Equal("Failsafe audit delivery unconfirmed.", error.Message);
    }
}
