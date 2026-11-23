using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptFeatureHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Feature = "korenet.settlement.dualApproval";

    private sealed class Sink : IKrptFeatureAuditSink
    {
        public List<KrptFeatureAudit> Events { get; } = [];
        public Func<KrptFeatureAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptFeatureAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> BothFeatureTriggers() =>
        new() { KrptFeatureEnabledHandler.Id, KrptFeatureDisabledHandler.Id };

    private static KrptFeatureHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink) =>
        triggerId == KrptFeatureEnabledHandler.Id
            ? new KrptFeatureEnabledHandler(registry, sink)
            : new KrptFeatureDisabledHandler(registry, sink);

    private static string ObservedState(string triggerId) =>
        triggerId == KrptFeatureEnabledHandler.Id ? "ENABLED" : "DISABLED";

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-feature-0001",
        CausationId = "cause-feature-0001",
        IdempotencyKey = "idem-feature-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        EntityId = Feature,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Theory]
    [MemberData(nameof(BothFeatureTriggers))]
    public async Task A_well_formed_flag_observation_validates_and_audits(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        Assert.Contains("\"flagMutatedByHandler\":false", result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.Equal(Feature, audit.FeatureKey);
        Assert.Equal("FEATURE_STATE_OBSERVED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(BothFeatureTriggers))]
    public async Task A_requested_state_contradicting_the_trigger_is_refused(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();
        var opposite = ObservedState(triggerId) == "ENABLED" ? "DISABLED" : "ENABLED";

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { RequestedState = opposite });

        Assert.False(result.Executed);
        Assert.Equal("STATE_CONTRADICTION", result.Detail);
        Assert.Equal("STATE_CONTRADICTION", Assert.Single(sink.Events).Status);
    }

    [Theory]
    [MemberData(nameof(BothFeatureTriggers))]
    public async Task A_matching_requested_state_is_accepted(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { RequestedState = ObservedState(triggerId).ToLowerInvariant() });

        Assert.True(result.Executed);
    }

    [Theory]
    [InlineData(null, Tenant, "FEATURE_MISSING")]
    [InlineData(Feature, null, "TENANT_MISSING")]
    public async Task An_observation_that_names_nothing_is_refused(string? feature, string? tenant, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptFeatureDisabledHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = feature, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(BothFeatureTriggers))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { Authorization = KrptAuthorization.Service });

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(BothFeatureTriggers))]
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

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptFeatureDisabledHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Feature flag audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Both_feature_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        dispatcher.Register(new KrptFeatureEnabledHandler(registry, sink));
        dispatcher.Register(new KrptFeatureDisabledHandler(registry, sink));

        foreach (var id in new[] { KrptFeatureEnabledHandler.Id, KrptFeatureDisabledHandler.Id })
        {
            var result = await dispatcher.DispatchAsync(Envelope(registry.Get(id)));

            Assert.True(result.Executed, id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }
}
