using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptIfichHandlerTests
{
    private const string Tenant = "7c3e19af-62b0-4d8e-a145-90fb2e7c4d63";
    private const string Source = "korenet-ifich-rule-engine-4";
    private const string Subject = "ifich-gate-item-5d9c07fa";

    private sealed class Sink : IKrptIfichAuditSink
    {
        public List<KrptIfichAudit> Events { get; } = [];
        public Func<KrptIfichAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptIfichAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryIfichTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("IFICH"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptIfichHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptIfichHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptIfichHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-ifich-0001",
        CausationId = "cause-ifich-0001",
        IdempotencyKey = "idem-ifich-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "ruleset-14"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_ifich_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("IFICH").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptIfichHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(7, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryIfichTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_outcome_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("RULE_EVALUATION_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "ruleEvaluatedByHandler", "checkPerformedByHandler",
            "itemBlockedByHandler", "itemReleasedByHandler", "escalationRaisedByHandler",
            "humanApprovalVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryIfichTrigger))]
    public async Task The_gated_subject_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Subject, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Subject),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("subjectReference").GetString());
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryIfichTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(mode => mode != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode })
                .WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// The two control triggers refuse the modes they declare. A handler that ran on EMERGENCY_STOP
    /// would be the block, and one that ran on APPROVAL_REQUIRED would be the release.
    /// </summary>
    [Theory]
    [InlineData("KRPT.IFICH.BLOCK", KrptExecutionMode.EmergencyStop)]
    [InlineData("KRPT.IFICH.RELEASE", KrptExecutionMode.ApprovalRequired)]
    public async Task The_control_triggers_refuse_the_mode_they_declare(
        string triggerId, KrptExecutionMode declared)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.Equal(declared, spec.Mode);
        Assert.Equal(KrptRisk.Critical, spec.Risk);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = declared })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>Guards the block/release pairing: a catalog edit must not quietly demote either
    /// control trigger to the tier of an ordinary check.</summary>
    [Fact]
    public void Block_is_an_emergency_stop_and_release_needs_human_approval()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptIfichBlockHandler.Id, out var block));
        Assert.True(registry.TryGet(KrptIfichReleaseHandler.Id, out var release));

        Assert.Equal(KrptExecutionMode.EmergencyStop, block.Mode);
        Assert.Equal(KrptExecutionMode.ApprovalRequired, release.Mode);
        Assert.Equal(KrptAuthorization.HumanApproval, release.Authorization);
        foreach (var spec in Registry().InDomain("IFICH"))
        {
            Assert.Equal("REGULATED", spec.AuditClassification);
        }
    }

    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Subject, "", Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptIfichReleaseHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptIfichReleaseHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"passed\":true}")]
    [InlineData("{\"blocked\":false}")]
    [InlineData("{\"released\":true}")]
    [InlineData("{\"verdict\":\"PASS\"}")]
    [InlineData("{\"gateDecision\":\"ALLOW\"}")]
    [InlineData("{\"nested\":{\"cleared\":true}}")]
    public void A_payload_stating_a_gate_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptIfichHandlerBase.AssertDecidesNothing(payload, KrptIfichReleaseHandler.Id));

        Assert.Contains("states a gate outcome", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"ruleCount\":9}")]
    [InlineData("{\"thresholdValue\":80}")]
    [InlineData("{\"severityScore\":3}")]
    public void A_payload_reporting_an_unmeasured_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptIfichHandlerBase.AssertDecidesNothing(payload, KrptIfichCheckHandler.Id));
    }

    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptIfichHandlerBase.AssertDecidesNothing(
                "{\"somethingHarmless\":7}", KrptIfichPassHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_subject_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptIfichBlockHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptIfichHandlerBase.AssertNoRawSubject(
                "{\"item\":\"" + Subject + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptIfichEscalateHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptIfichEscalateHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptIfichFailHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptIfichFailHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>PASS and BLOCK are the two ends of the gate; an envelope for one must never be
    /// handled by the other.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_trigger_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptIfichPassHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptIfichPassHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptIfichBlockHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>The only three-segment id in the domain; the event name must not lose a segment.</summary>
    [Fact]
    public async Task The_rule_load_trigger_keeps_both_name_segments_in_its_event()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptIfichRuleLoadHandler.Id, out var spec));
        var sink = new Sink();

        await Handler(KrptIfichRuleLoadHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.Equal("krpt.ifich.rule.load.completed", sink.Events.Single().EventType);
    }
}
