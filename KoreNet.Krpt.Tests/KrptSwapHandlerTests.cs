using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSwapHandlerTests
{
    private const string Tenant = "5d9a2c71-88be-4e30-97f1-6b04ac3e51d8";
    private const string Source = "korenet-swap-venue-core-0";
    private const string SubjectRef = "swap-counterparty-za-4f19c73ba8";

    private sealed class Sink : IKrptSwapAuditSink
    {
        public List<KrptSwapAudit> Events { get; } = [];
        public Func<KrptSwapAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptSwapAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EverySwapTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("SWAP"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptSwapHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptSwapHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptSwapHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-swap-0001",
        CausationId = "cause-swap-0001",
        IdempotencyKey = "idem-swap-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = SubjectRef,
        ExternalSystemReferences = [SubjectRef, "swap-batch-9"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_swap_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("SWAP").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptSwapHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EverySwapTrigger))]
    public async Task A_sourced_swap_event_is_recorded_and_nothing_is_swapped(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("SWAP_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "quoteProducedByHandler", "riskCheckPerformedByHandler",
            "approvalGrantedByHandler", "swapExecutedByHandler", "settlementPerformedByHandler",
            "reversalPerformedByHandler", "sanctionsScreenedByHandler", "jurisdictionVerifiedByHandler",
            "financialStateChanged", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EverySwapTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(m => m != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// EXECUTE and SETTLE declare CONTROLLED_EXECUTION, AUTHORIZE and REVERSE are HUMAN_APPROVAL at
    /// APPROVAL_REQUIRED, REQUEST is PROPOSE and RECONCILE is RECONCILE. Nothing here swaps, settles
    /// or unwinds anything, so for all seven the mode the catalog declares is exactly the one the
    /// handler must refuse. Driven off the catalog so it cannot quietly become vacuous.
    /// </summary>
    [Theory]
    [MemberData(nameof(EverySwapTrigger))]
    public async Task A_trigger_declaring_a_mode_other_than_validate_refuses_its_own_mode(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        if (spec.Mode == KrptExecutionMode.Validate)
        {
            return;
        }

        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode });

        Assert.False(result.Executed, $"{triggerId} performed its declared {spec.Mode}");
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// Guards the test above. RISK_CHECK is the one trigger already declared VALIDATE, so it is the
    /// only one answered in its own declared mode; the other seven must be refusals.
    /// </summary>
    [Fact]
    public void Risk_check_is_the_only_swap_trigger_declared_validate()
    {
        var byMode = Registry().InDomain("SWAP").ToLookup(s => s.Mode == KrptExecutionMode.Validate);

        Assert.Equal(KrptSwapRiskCheckHandler.Id, Assert.Single(byMode[true]).Id);
        Assert.Equal(7, byMode[false].Count());
    }

    /// <summary>The two triggers that would actually move value, stated explicitly.</summary>
    [Fact]
    public void Execute_and_settle_are_controlled_execution_at_critical_risk()
    {
        var registry = Registry();
        foreach (var id in new[] { KrptSwapExecuteHandler.Id, KrptSwapSettleHandler.Id })
        {
            Assert.True(registry.TryGet(id, out var spec));
            Assert.Equal(KrptExecutionMode.ControlledExecution, spec.Mode);
            Assert.Equal(KrptRisk.Critical, spec.Risk);
        }
    }

    [Theory]
    [InlineData("", Tenant, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(SubjectRef, "", "TENANT_MISSING")]
    public async Task Unattributable_swap_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptSwapRiskCheckHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptSwapRiskCheckHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task A_swap_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptSwapRiskCheckHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptSwapRiskCheckHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EverySwapTrigger))]
    public async Task The_raw_subject_identifier_never_reaches_an_audit_or_a_result(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.DoesNotContain(SubjectRef, result.Detail!, StringComparison.Ordinal);
        Assert.DoesNotContain(SubjectRef, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(SubjectRef), result.Detail!, StringComparison.Ordinal);
    }

    /// <summary>
    /// The catalog lists sanctions, jurisdiction and counterparty checks as part of this domain,
    /// which is exactly why a payload asserting one was cleared is refused: nothing here screened
    /// anybody, and a swap audit is where such a claim would be believed.
    /// </summary>
    [Theory]
    [InlineData("{\"sanctionsCleared\":\"reported\"}", "sanctionsCleared")]
    [InlineData("{\"jurisdictionApproved\":\"reported\"}", "jurisdictionApproved")]
    [InlineData("{\"screeningResult\":\"reported\"}", "screeningResult")]
    [InlineData("{\"counterpartyApproved\":\"reported\"}", "counterpartyApproved")]
    public void A_payload_asserting_a_compliance_verdict_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptSwapHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptSwapRiskCheckHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
        Assert.Contains("verdict", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"slippage\":\"reported\"}", "slippage")]
    [InlineData("{\"notional\":\"reported\"}", "notional")]
    [InlineData("{\"rate\":\"reported\"}", "rate")]
    public void A_payload_naming_an_uncomputed_swap_figure_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptSwapHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptSwapExecuteHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    /// <summary>A slippage tolerance is just a number, which is the other reason numbers are refused.</summary>
    [Theory]
    [InlineData("{\"value\":0.005}")]
    [InlineData("{\"nested\":{\"value\":1250000}}")]
    [InlineData("[{\"value\":3}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptSwapHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptSwapSettleHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_subject_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptSwapAuthorizeHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptSwapHandlerBase.AssertNoRawSubject($"{{\"counterparty\":\"{SubjectRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptSwapReverseHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptSwapReverseHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptSwapExecuteHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptSwapRiskCheckHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptSwapRiskCheckHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
