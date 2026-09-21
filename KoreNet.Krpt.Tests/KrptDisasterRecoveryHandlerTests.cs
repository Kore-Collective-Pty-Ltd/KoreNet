using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptDisasterRecoveryHandlerTests
{
    private const string Tenant = "5c83d1fe-72ab-4d09-9e14-6b7f2a0c85d3";
    private const string Source = "korenet-dr-observer-0";
    private const string Site = "dr-site-eu-west-replica-04";

    /// <summary>
    /// VERIFY and RECONCILE declare read-only modes and are implemented in KrptRecoveryHandlers,
    /// which compares caller-supplied manifests. They are the only DR triggers that accept their
    /// declared mode, so they are not part of this family.
    /// </summary>
    private static readonly string[] HandledElsewhere = ["KRPT.DR.VERIFY", "KRPT.DR.RECONCILE"];

    private sealed class Sink : IKrptDisasterRecoveryAuditSink
    {
        public List<KrptDisasterRecoveryAudit> Events { get; } = [];
        public Func<KrptDisasterRecoveryAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptDisasterRecoveryAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryLifecycleTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("DR")
            .Where(spec => !HandledElsewhere.Contains(spec.Id)))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptDisasterRecoveryHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptDisasterRecoveryHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptDisasterRecoveryHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-dr-0001",
        CausationId = "cause-dr-0001",
        IdempotencyKey = "idem-dr-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Site,
        ExternalSystemReferences = [Site, "dr-plan-7"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_dr_lifecycle_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("DR").Select(spec => spec.Id)
            .Where(id => !HandledElsewhere.Contains(id))
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptDisasterRecoveryHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    /// <summary>Guards the exclusion above: silently growing it would hide a missing handler.</summary>
    [Fact]
    public void The_dr_domain_is_five_lifecycle_triggers_plus_two_read_only_ones()
    {
        var all = Registry().InDomain("DR").Select(spec => spec.Id).ToArray();

        Assert.Equal(7, all.Length);
        Assert.All(HandledElsewhere, id => Assert.Contains(id, all));
    }

    [Theory]
    [MemberData(nameof(EveryLifecycleTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_recovery_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("RECOVERY_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "snapshotTakenByHandler", "backupPerformedByHandler",
            "failoverPerformedByHandler", "restorePerformedByHandler", "failbackPerformedByHandler",
            "recoveryPointVerified", "replicaIntegrityVerified", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryLifecycleTrigger))]
    public async Task The_site_identifier_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Site, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Site),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("subjectReference").GetString());
        Assert.DoesNotContain(Site, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryLifecycleTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(mode => mode != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode }).WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// Accepting the declared mode would be the actuation this layer does not perform: a handler
    /// that ran on APPROVAL_REQUIRED would be asserting the failover took place.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryLifecycleTrigger))]
    public async Task Each_trigger_refuses_the_mode_it_declares(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.NotEqual(KrptExecutionMode.Validate, spec.Mode);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed, $"{triggerId} accepted its declared {spec.Mode}");
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>Guards the test above: if the catalog changed, it would silently go vacuous.</summary>
    [Fact]
    public void Two_lifecycle_triggers_are_controlled_execution_and_three_are_approval_required()
    {
        var byMode = Registry().InDomain("DR")
            .Where(spec => !HandledElsewhere.Contains(spec.Id)).ToLookup(spec => spec.Mode);

        Assert.Equal(2, byMode[KrptExecutionMode.ControlledExecution].Count());
        Assert.Equal(3, byMode[KrptExecutionMode.ApprovalRequired].Count());
    }

    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Site, "", Source, "TENANT_MISSING")]
    [InlineData(Site, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDrFailoverHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDrFailoverHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"failedOver\":true}")]
    [InlineData("{\"dataRestored\":true}")]
    [InlineData("{\"backupCompleted\":true}")]
    [InlineData("{\"siteActive\":true}")]
    [InlineData("{\"nested\":{\"serviceRestored\":false}}")]
    public void A_payload_claiming_a_recovery_occurred_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDisasterRecoveryHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptDrFailoverHandler.Id));

        Assert.Contains("asserts a recovery nothing in this path", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"rpo\":0}")]
    [InlineData("{\"bytesRestored\":4096}")]
    [InlineData("{\"replicaLag\":12}")]
    public void A_payload_reporting_an_unmeasured_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptDisasterRecoveryHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptDrFailoverHandler.Id));
    }

    /// <summary>
    /// A bare number is refused before any name check, because a digit-matching guard also matches
    /// the digits inside a timestamp - and an RTO is just a number.
    /// </summary>
    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDisasterRecoveryHandlerBase.AssertReportsNoMeasuredFigure(
                "{\"somethingHarmless\":7}", KrptDrSnapshotHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_site_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDrSnapshotHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDisasterRecoveryHandlerBase.AssertNoRawSubject(
                "{\"site\":\"" + Site + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDrRestoreHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptDrRestoreHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDrFailbackHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDrFailbackHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_envelope_addressed_to_another_trigger_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDrBackupHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDrBackupHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptDrSnapshotHandler.Id }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
