using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptGetbackHandlerTests
{
    private const string Tenant = "d70f2c58-13ab-4e69-8720-5ce41b9d0af3";
    private const string Source = "korenet-getback-case-system-1";
    private const string Subject = "getback-claim-7b04e6d2";

    private sealed class Sink : IKrptGetbackAuditSink
    {
        public List<KrptGetbackAudit> Events { get; } = [];
        public Func<KrptGetbackAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptGetbackAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryGetbackTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("GETBACK"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    /// <summary>RECONCILE accepts its own read-only mode; the rest accept VALIDATE.</summary>
    private static KrptExecutionMode AcceptedMode(string triggerId) =>
        triggerId == KrptGetbackReconcileHandler.Id
            ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate;

    private static KrptGetbackHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptGetbackHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptGetbackHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-getback-0001",
        CausationId = "cause-getback-0001",
        IdempotencyKey = "idem-getback-0001",
        ExecutionMode = AcceptedMode(spec.Id),
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "case-file-88"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_getback_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("GETBACK").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptGetbackHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(8, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryGetbackTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_recovery_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("RESTITUTION_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "claimVerifiedByHandler", "evidenceValidatedByHandler",
            "reviewPerformedByHandler", "recoveryApprovedByHandler", "fundsRecoveredByHandler",
            "reconciliationPerformedByHandler", "caseClosedByHandler", "humanApprovalVerified",
            "makerCheckerVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryGetbackTrigger))]
    public async Task The_claimant_reference_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.Equal("RESTRICTED", spec.DataClassification);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Subject, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Subject),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("subjectReference").GetString());
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryGetbackTrigger))]
    public async Task Only_the_one_accepted_read_only_mode_is_allowed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(mode => mode != AcceptedMode(triggerId)))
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
    /// RECOVER is the step where money goes back. It must refuse the mode it declares, or the
    /// handler would be the recovery rather than a record of one.
    /// </summary>
    [Fact]
    public async Task Recover_refuses_controlled_execution_and_is_critical_under_maker_checker()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGetbackRecoverHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.ControlledExecution, spec.Mode);
        Assert.Equal(KrptRisk.Critical, spec.Risk);
        Assert.Equal(KrptAuthorization.MakerChecker, spec.Authorization);
        var sink = new Sink();

        var result = await Handler(KrptGetbackRecoverHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>Guards the domain's posture: every trigger is REGULATED over RESTRICTED data, and
    /// a catalog edit must not quietly relax either.</summary>
    [Fact]
    public void The_whole_domain_is_regulated_over_restricted_data()
    {
        foreach (var spec in Registry().InDomain("GETBACK"))
        {
            Assert.Equal("REGULATED", spec.AuditClassification);
            Assert.Equal("RESTRICTED", spec.DataClassification);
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
        Assert.True(registry.TryGet(KrptGetbackRecoverHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptGetbackRecoverHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"recovered\":true}")]
    [InlineData("{\"refunded\":true}")]
    [InlineData("{\"settled\":true}")]
    [InlineData("{\"credited\":true}")]
    [InlineData("{\"nested\":{\"restituted\":false}}")]
    public void A_payload_asserting_a_recovery_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptGetbackHandlerBase.AssertRecoversNothing(payload, KrptGetbackRecoverHandler.Id));

        Assert.Contains("asserts a recovery outcome", error.Message, StringComparison.Ordinal);
    }

    /// <summary>
    /// In a restitution record an amount is the substance of the claim, so no numeric value
    /// survives - but the two guards give different reasons. A field the domain names (claimAmount,
    /// recoveredAmount) is refused for asserting a figure the handler never measured; anything else
    /// is refused by the numeric guard itself, which is what makes the cover absolute.
    /// </summary>
    [Theory]
    [InlineData("{\"recoveredAmount\":25000}")]
    [InlineData("{\"claimAmount\":1}")]
    [InlineData("{\"somethingHarmless\":7}")]
    public void No_numeric_value_survives_however_the_field_is_named(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptGetbackHandlerBase.AssertRecoversNothing(payload, KrptGetbackRecoverHandler.Id));
    }

    [Fact]
    public void An_unnamed_number_is_refused_by_the_numeric_guard_itself()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptGetbackHandlerBase.AssertRecoversNothing(
                "{\"somethingHarmless\":7}", KrptGetbackRecoverHandler.Id));

        Assert.Contains("an amount is the substance of the claim", error.Message,
            StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_claimant_reference_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGetbackClaimHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptGetbackHandlerBase.AssertNoRawSubject(
                "{\"claimant\":\"" + Subject + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGetbackApproveHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptGetbackApproveHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGetbackApproveHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptGetbackApproveHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>APPROVE and RECOVER are adjacent steps; an envelope for one must never be handled
    /// by the other.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_step_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGetbackApproveHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptGetbackApproveHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptGetbackRecoverHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
