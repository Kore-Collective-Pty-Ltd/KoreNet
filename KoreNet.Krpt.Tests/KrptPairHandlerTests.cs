using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptPairHandlerTests
{
    private const string Tenant = "b704e2d8-51ac-4f39-8267-1cd35ba09e47";
    private const string Source = "korenet-pair-venue-1";
    private const string Subject = "pair-listing-4e28ca13";

    private sealed class Sink : IKrptPairAuditSink
    {
        public List<KrptPairAudit> Events { get; } = [];
        public Func<KrptPairAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptPairAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryPairTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("PAIR"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    /// <summary>RECONCILE accepts its own read-only mode; the rest accept VALIDATE.</summary>
    private static KrptExecutionMode AcceptedMode(string triggerId) =>
        triggerId == KrptPairReconcileHandler.Id
            ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate;

    private static KrptPairHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptPairHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptPairHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-pair-0001",
        CausationId = "cause-pair-0001",
        IdempotencyKey = "idem-pair-0001",
        ExecutionMode = AcceptedMode(spec.Id),
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "venue-ref-08"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_pair_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("PAIR").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptPairHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(6, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryPairTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_listing_change_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("PAIR_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "pairCreatedByHandler", "pairValidatedByHandler",
            "pairActivatedByHandler", "tradingPausedByHandler", "pairDeprecatedByHandler",
            "reconciliationPerformedByHandler", "humanApprovalVerified",
            "operatorAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// "Market access is policy-controlled", encoded in the authorizations. ACTIVATE is the only
    /// CRITICAL trigger and the only one under HUMAN_APPROVAL; PAUSE is an EMERGENCY_STOP needing
    /// only an OPERATOR. Cheap to halt a market, expensive to open one - asserted so an edit that
    /// levelled them would fail rather than pass quietly.
    /// </summary>
    [Fact]
    public void Opening_a_market_needs_human_approval_but_halting_it_needs_one_operator()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPairActivateHandler.Id, out var activate));
        Assert.True(registry.TryGet(KrptPairPauseHandler.Id, out var pause));

        Assert.Equal(KrptAuthorization.HumanApproval, activate.Authorization);
        Assert.Equal(KrptRisk.Critical, activate.Risk);
        Assert.Equal(KrptAuthorization.Operator, pause.Authorization);
        Assert.Equal(KrptExecutionMode.EmergencyStop, pause.Mode);

        var critical = Registry().InDomain("PAIR")
            .Where(spec => spec.Risk == KrptRisk.Critical).Select(spec => spec.Id).ToArray();
        Assert.Equal(KrptPairActivateHandler.Id, Assert.Single(critical));

        var operatorAuthorized = Registry().InDomain("PAIR")
            .Where(spec => spec.Authorization == KrptAuthorization.Operator)
            .Select(spec => spec.Id).ToArray();
        Assert.Equal(KrptPairPauseHandler.Id, Assert.Single(operatorAuthorized));
    }

    [Theory]
    [MemberData(nameof(EveryPairTrigger))]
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

    /// <summary>ACTIVATE and PAUSE are the two that change market state; both must refuse the mode
    /// they declare, or the handler would be the change rather than a record of one.</summary>
    [Theory]
    [InlineData("KRPT.PAIR.ACTIVATE")]
    [InlineData("KRPT.PAIR.PAUSE")]
    [InlineData("KRPT.PAIR.DEPRECATE")]
    public async Task The_market_changing_triggers_refuse_the_mode_they_declare(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.NotEqual(KrptExecutionMode.Validate, spec.Mode);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>VALIDATE and RECONCILE are read-only and each declares the mode the handler
    /// accepts, so both run rather than refuse.</summary>
    [Theory]
    [InlineData("KRPT.PAIR.VALIDATE")]
    [InlineData("KRPT.PAIR.RECONCILE")]
    public async Task The_read_only_triggers_accept_the_mode_they_declare(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));

        var result = await Handler(triggerId, registry, new Sink())
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        Assert.Equal("PAIR_EVENT_RECORDED",
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("status").GetString());
    }

    /// <summary>The domain is INTERNAL, so the shared KrptPii detector is inert and the
    /// family-local guard is what protects the reference.</summary>
    [Fact]
    public void The_shared_pii_detector_is_inert_so_the_family_guard_is_load_bearing()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPairActivateHandler.Id, out var spec));
        var envelope = Envelope(spec);

        Assert.Equal("INTERNAL", spec.DataClassification);
        Assert.False(KrptPii.IsPiiClassified(envelope));

        var leak = "{\"pair\":\"" + Subject + "\"}";
        KrptPii.AssertNoRawSubject(leak, envelope);
        Assert.Throws<InvalidOperationException>(() =>
            KrptPairHandlerBase.AssertNoRawSubject(leak, envelope));
    }

    [Fact]
    public void The_whole_domain_is_financial_over_internal_data()
    {
        foreach (var spec in Registry().InDomain("PAIR"))
        {
            Assert.Equal("FINANCIAL", spec.AuditClassification);
            Assert.Equal("INTERNAL", spec.DataClassification);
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
        Assert.True(registry.TryGet(KrptPairActivateHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptPairActivateHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"activated\":true}")]
    [InlineData("{\"listed\":true}")]
    [InlineData("{\"halted\":true}")]
    [InlineData("{\"delisted\":true}")]
    [InlineData("{\"nested\":{\"tradable\":false}}")]
    public void A_payload_asserting_a_listing_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptPairHandlerBase.AssertOpensNoMarket(payload, KrptPairActivateHandler.Id));

        Assert.Contains("asserts a listing outcome", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"price\":42000}")]
    [InlineData("{\"tickSize\":1}")]
    [InlineData("{\"somethingHarmless\":7}")]
    public void No_numeric_value_survives_however_the_field_is_named(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptPairHandlerBase.AssertOpensNoMarket(payload, KrptPairActivateHandler.Id));
    }

    [Fact]
    public void An_unnamed_number_is_refused_by_the_numeric_guard_itself()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptPairHandlerBase.AssertOpensNoMarket(
                "{\"somethingHarmless\":7}", KrptPairActivateHandler.Id));

        Assert.Contains("a figure is a price, a size or a limit", error.Message,
            StringComparison.Ordinal);
    }

    /// <summary>The emitted detail must survive the family's own guards - a "we did not do this"
    /// flag that collided with a blocklist would make every dispatch throw.</summary>
    [Fact]
    public async Task The_emitted_detail_passes_the_guards_it_is_published_through()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPairCreateHandler.Id, out var spec));

        var result = await Handler(KrptPairCreateHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        KrptPairHandlerBase.AssertOpensNoMarket(result.Detail, KrptPairCreateHandler.Id);
        KrptPairHandlerBase.AssertNoRawSubject(result.Detail, Envelope(spec));
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPairActivateHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptPairActivateHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPairCreateHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptPairCreateHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>ACTIVATE and DEPRECATE are opposites in effect; an envelope for one must never be
    /// handled by the other.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_step_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPairActivateHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptPairActivateHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptPairDeprecateHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
