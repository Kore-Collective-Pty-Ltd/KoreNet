using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// MONETARY_LEGACY is the domain where fabricated evidence is most expensive: a handler that
/// claimed it had redeemed, converted or extinguished an instrument would be asserting something
/// about a real person's money that nothing in this process can substantiate. These tests pin the
/// non-assertion, not the arithmetic.
/// </summary>
public sealed class KrptMonetaryLegacyHandlerTests
{
    private const string Domain = "MONETARY_LEGACY";
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "korelegacy-instrument-register-0";
    private const string Instrument = "LEGACY-INSTR-0001";

    private sealed class Sink : IKrptMonetaryLegacyAuditSink
    {
        public List<KrptMonetaryLegacyAudit> Events { get; } = [];
        public Func<KrptMonetaryLegacyAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptMonetaryLegacyAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryMonetaryLegacyTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain(Domain))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptMonetaryLegacyHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptMonetaryLegacyHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptMonetaryLegacyHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-monetary-legacy-0001",
        CausationId = "cause-monetary-legacy-0001",
        IdempotencyKey = "idem-monetary-legacy-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Instrument,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_monetary_legacy_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain(Domain).Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptMonetaryLegacyHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, implemented);
    }

    [Fact]
    public void The_shared_base_declares_no_canonical_identity_of_its_own()
    {
        Assert.True(typeof(KrptMonetaryLegacyHandlerBase).IsAbstract);
        Assert.Null(typeof(KrptMonetaryLegacyHandlerBase).GetField("Id"));
    }

    [Theory]
    [MemberData(nameof(EveryMonetaryLegacyTrigger))]
    public async Task A_well_formed_report_is_recorded_and_audited(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("MONETARY_LEGACY_EVENT_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.StartsWith("krpt.monetary.legacy.", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(Source, audit.SourceSystem);
        Assert.Equal(Instrument, audit.InstrumentReference);
    }

    /// <summary>
    /// The domain invariant is that a real-world monetary claim is never extinguished because an
    /// event occurred. A handler with no ledger, no rail and no legal-authority client may report
    /// only that something was said, and by whom.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryMonetaryLegacyTrigger))]
    public async Task No_handler_claims_monetary_state_changed_or_verified(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        foreach (var claim in new[]
                 {
                     "monetaryStateChangedByHandler", "financialStateChanged", "externalAuthorityVerified",
                     "legalAuthorityVerified", "claimExtinguishedByHandler", "amountVerifiedByHandler",
                     "supplyVerifiedByHandler", "backingVerifiedByHandler", "onChainVerified",
                 })
        {
            Assert.Contains($"\"{claim}\":false", result.Detail);
            Assert.DoesNotContain($"\"{claim}\":true", result.Detail);
        }

        Assert.Contains($"\"reportedBy\":\"{Source}\"", result.Detail);
        foreach (var banned in new[] { "txHash", "tx_hash", "transactionHash", "anchorHash" })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", JsonSerializer.Serialize(sink.Events),
                StringComparison.OrdinalIgnoreCase);
        }
    }

    /// <summary>
    /// A chain-shaped reference on BURN_RECORD is described by shape only. A burn someone else
    /// observed is not a burn this handler verified, and it extinguishes no claim.
    /// </summary>
    [Fact]
    public async Task A_reported_burn_is_shape_described_and_extinguishes_nothing()
    {
        const string hashShaped = "0x9f2c4a176b834d219e550ac7134bb8104f7d3c62a1b08e95cd47206f3ab1e8d4";
        var registry = Registry();
        var spec = registry.Get(KrptMonetaryLegacyBurnRecordHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = hashShaped });

        Assert.True(result.Executed);
        Assert.Contains("transaction-hash-shaped-unverified", result.Detail);
        Assert.Contains("\"claimExtinguishedByHandler\":false", result.Detail);
        Assert.Equal("transaction-hash-shaped-unverified", Assert.Single(sink.Events).ReferenceShape);
    }

    [Theory]
    [InlineData(null, Tenant, Source, "INSTRUMENT_REFERENCE_MISSING")]
    [InlineData(Instrument, null, Source, "TENANT_MISSING")]
    [InlineData(Instrument, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_report_is_refused_and_still_audited(
        string? instrument, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptMonetaryLegacyExtinguishHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = instrument, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Theory]
    [MemberData(nameof(EveryMonetaryLegacyTrigger))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { AuditClassification = "OPERATIONAL" });

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryMonetaryLegacyTrigger))]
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

    /// <summary>No handler in this domain actuates, so no execution mode beyond Validate is accepted.</summary>
    [Theory]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.Mirror)]
    public async Task An_actuating_mode_is_never_authorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(KrptMonetaryLegacyRedeemHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptMonetaryLegacyFinalizeHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Monetary legacy audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_monetary_legacy_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain(Domain))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var ungated = registry.InDomain(Domain).Where(s => !s.IsGated).ToArray();
        Assert.NotEmpty(ungated);
        foreach (var spec in ungated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }

    /// <summary>
    /// The gated triggers are the ones that would move or destroy a claim. They must stay
    /// unreachable without an approval gate even though the handler is registered.
    /// </summary>
    [Fact]
    public async Task Gated_monetary_legacy_triggers_are_refused_without_an_approval_gate()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain(Domain))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var gated = registry.InDomain(Domain).Where(s => s.IsGated).ToArray();
        Assert.NotEmpty(gated);
        foreach (var spec in gated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.False(result.Executed, spec.Id);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        }

        Assert.Empty(sink.Events);
    }
}
