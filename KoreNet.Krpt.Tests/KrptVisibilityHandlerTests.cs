using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptVisibilityHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Sweep = "OMEGA-SWEEP-2026-09-14-0001";

    private sealed class Sink : IKrptVisibilityAuditSink
    {
        public List<KrptVisibilityAudit> Events { get; } = [];
        public Func<KrptVisibilityAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptVisibilityAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryVisibilityTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("VISIBILITY"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptVisibilityHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptVisibilityHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptVisibilityHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-visibility-0001",
        CausationId = "cause-visibility-0001",
        IdempotencyKey = "idem-visibility-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        EntityId = Sweep,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_visibility_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("VISIBILITY").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptVisibilityHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryVisibilityTrigger))]
    public async Task A_well_formed_observation_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        Assert.Equal("VISIBILITY_OBSERVATION_RECORDED", Assert.Single(sink.Events).Status);
    }

    /// <summary>
    /// The final sweep in OmegaUltraVisibilityService asserts every position is SPENDABLE with the
    /// full balance available. No trigger may present itself as having produced that claim.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryVisibilityTrigger))]
    public async Task No_trigger_invokes_a_sweep_or_asserts_spendability(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.Contains("\"sweepInvokedByHandler\":false", result.Detail);
        Assert.Contains("\"positionsAssertedSpendable\":false", result.Detail);
        Assert.Contains("\"externalAuthorityVerified\":false", result.Detail);
        // Ordinal: the APO state the service writes is the uppercase literal. A case-insensitive
        // check would match the camelCase field name above, which is the denial, not a claim.
        Assert.DoesNotContain("SPENDABLE", result.Detail, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryVisibilityTrigger))]
    public async Task A_caller_cannot_widen_the_boundary_past_internal_truth(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { Boundary = KrptBoundary.ExternalVerifiedFact });

        Assert.False(result.Executed);
        // Spec-match runs first, so a widened boundary is caught before it can be recorded.
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryVisibilityTrigger))]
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
    public async Task An_observation_naming_no_sweep_is_refused_and_still_audited()
    {
        var registry = Registry();
        var spec = registry.Get(KrptVisibilitySweepRunHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = null });

        Assert.False(result.Executed);
        Assert.Equal("SWEEP_REFERENCE_MISSING", result.Detail);
        Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The 12-month sovereign artifacts assert authority=SOVEREIGN and status=SYNCHRONIZED, none
    /// of which is externally verified; the catalog pins it to HUMAN_APPROVAL for that reason.
    /// </summary>
    [Fact]
    public void The_sovereign_12month_trigger_remains_gated()
    {
        var spec = Registry().Get(KrptVisibilitySovereign12MonthHandler.Id);

        Assert.True(spec.IsGated);
        Assert.Equal(KrptAuthorization.HumanApproval, spec.Authorization);
        Assert.Equal(KrptBoundary.InternalTruth, spec.Boundary);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptVisibilitySweepRunHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Visibility audit delivery unconfirmed.", error.Message);
    }
}
