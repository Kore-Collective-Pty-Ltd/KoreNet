using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// GRU is reference-unit valuation, pegging, reserve validation and arbitrage, and the catalog
/// says pegging must derive from independently verified data. Nothing in a KRPT envelope is
/// independently verified data, so these tests pin what the handlers refuse to assert: no peg is
/// set, nothing is revalued, no reserve is verified, and no figure is ever emitted. A handler
/// that published a rate would be manufacturing exactly the evidence the domain demands.
/// </summary>
public sealed class KrptGruHandlerTests
{
    private const string Domain = "GRU";
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "koreoracle-gru-feed-0";
    private const string Unit = "GRU-REF-UNIT-0001";

    private sealed class Sink : IKrptGruAuditSink
    {
        public List<KrptGruAudit> Events { get; } = [];
        public Func<KrptGruAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptGruAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    /// <summary>
    /// Fails on any JSON number anywhere in the payload. Parsed rather than pattern-matched: a
    /// timestamp's own colons look like a figure to a regex, and "probably no number" is not the
    /// property being claimed.
    /// </summary>
    private static void AssertNoFigure(string? json)
    {
        Assert.NotNull(json);
        using var document = JsonDocument.Parse(json);
        Walk(document.RootElement);

        static void Walk(JsonElement element)
        {
            Assert.NotEqual(JsonValueKind.Number, element.ValueKind);
            switch (element.ValueKind)
            {
                case JsonValueKind.Object:
                    foreach (var property in element.EnumerateObject()) Walk(property.Value);
                    break;
                case JsonValueKind.Array:
                    foreach (var item in element.EnumerateArray()) Walk(item);
                    break;
            }
        }
    }

    public static TheoryData<string> EveryGruTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain(Domain))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptGruHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptGruHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptGruHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-gru-alpha",
        CausationId = "cause-gru-alpha",
        IdempotencyKey = "idem-gru-alpha",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Unit,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_gru_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain(Domain).Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptGruHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, implemented);
    }

    [Fact]
    public void The_shared_base_declares_no_canonical_identity_of_its_own()
    {
        Assert.True(typeof(KrptGruHandlerBase).IsAbstract);
        Assert.Null(typeof(KrptGruHandlerBase).GetField("Id"));
    }

    [Theory]
    [MemberData(nameof(EveryGruTrigger))]
    public async Task A_well_formed_report_is_recorded_and_audited(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("GRU_VALUATION_REPORT_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.StartsWith("krpt.gru.", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(Unit, audit.UnitReference);
        Assert.Equal(Source, audit.SourceSystem);
        Assert.Equal(Tenant, audit.OrganizationId);
    }

    /// <summary>
    /// The critical property of this domain. REVALUE and PEG.APPROVE sound like actuation and are
    /// not: no rate is verified, no peg is set, no reserve is confirmed, and no figure is carried
    /// anywhere, because a number in this record would be indistinguishable from a real valuation.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryGruTrigger))]
    public async Task No_handler_claims_a_valuation_or_emits_a_figure(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        foreach (var claim in new[]
                 {
                     "revaluedByHandler", "pegSetByHandler", "valuationVerifiedByHandler",
                     "reserveVerifiedByHandler", "arbitrageExecutedByHandler",
                     "independentDataVerifiedByHandler", "financialStateChanged",
                     "externalAuthorityVerified", "onChainVerified",
                 })
        {
            Assert.Contains($"\"{claim}\":false", result.Detail);
            Assert.DoesNotContain($"\"{claim}\":true", result.Detail);
        }

        Assert.Contains($"\"reportedBy\":\"{Source}\"", result.Detail);
        AssertNoFigure(result.Detail);
        AssertNoFigure(JsonSerializer.Serialize(sink.Events));
        foreach (var banned in new[] { "txHash", "tx_hash", "transactionHash", "anchorHash" })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", JsonSerializer.Serialize(sink.Events),
                StringComparison.OrdinalIgnoreCase);
        }
    }

    /// <summary>
    /// A rate pasted into the subject field is a valuation, not an identifier. Echoing it would
    /// put an unverified figure into the audit trail under a field that looks like a reference.
    /// </summary>
    [Theory]
    [InlineData("1.0842")]
    [InlineData("-0.5")]
    [InlineData("42")]
    [InlineData("1e-3")]
    public async Task A_bare_number_is_refused_as_a_unit_reference(string reference)
    {
        var registry = Registry();
        var spec = registry.Get(KrptGruRevalueHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = reference });

        Assert.False(result.Executed);
        Assert.Equal("UNIT_REFERENCE_IS_A_BARE_VALUE", result.Detail);
        Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(null, Tenant, Source, "UNIT_REFERENCE_MISSING")]
    [InlineData(Unit, null, Source, "TENANT_MISSING")]
    [InlineData(Unit, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_report_is_refused_and_still_audited(
        string? unit, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptGruPegApproveHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = unit, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Theory]
    [MemberData(nameof(EveryGruTrigger))]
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
    [MemberData(nameof(EveryGruTrigger))]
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

    /// <summary>
    /// The catalog declares APPROVAL_REQUIRED, PROPOSE, CONTROLLED_EXECUTION and EMERGENCY_STOP
    /// across GRU. None is honoured: no handler here pegs, revalues or trades, so a mode that
    /// asks it to is refused outright rather than silently downgraded to a recording.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.Mirror)]
    public async Task An_actuating_mode_is_never_authorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(KrptGruPegActivateHandler.Id);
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
        var spec = registry.Get(KrptGruReserveValidateHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("GRU audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_gru_triggers_are_reachable_through_the_dispatcher()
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
    /// The QUORUM and HUMAN_APPROVAL triggers - CREATE, REVALUE, the peg decisions and the
    /// arbitrage execution - must stay unreachable without an approval gate even though a handler
    /// is registered, and must refuse as unauthorized rather than as unimplemented.
    /// </summary>
    [Fact]
    public async Task Gated_gru_triggers_are_refused_without_an_approval_gate()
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
