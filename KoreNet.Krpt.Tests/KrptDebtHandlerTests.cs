using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptDebtHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "korenet-obligations-register-0";
    private const string DebtRef = "debt-za-absa-2026-0f3c9a71";

    private sealed class Sink : IKrptDebtAuditSink
    {
        public List<KrptDebtAudit> Events { get; } = [];
        public Func<KrptDebtAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptDebtAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryDebtTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("DEBT"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptDebtHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptDebtHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptDebtHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-debt-0001",
        CausationId = "cause-debt-0001",
        IdempotencyKey = "idem-debt-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = DebtRef,
        ExternalSystemReferences = [DebtRef, "obligation-batch-9"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_debt_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("DEBT").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptDebtHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryDebtTrigger))]
    public async Task A_sourced_debt_event_is_recorded_and_no_obligation_moves(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("DEBT_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "debtVerified", "debtClassifiedByHandler", "counterpartyMatched",
            "settlementProposedByHandler", "settlementApprovedByHandler", "settlementExecutedByHandler",
            "debtDischargedByHandler", "obligationExtinguished", "reconciled", "financialStateChanged",
            "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// SETTLEMENT.EXECUTE is a CONTROLLED_EXECUTION command and DISCHARGE extinguishes the
    /// obligation. Nothing here settles or discharges anything, so the mode each trigger declares
    /// is exactly the one it must refuse.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryDebtTrigger))]
    public async Task The_declared_execution_mode_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in new[] { KrptExecutionMode.ControlledExecution, KrptExecutionMode.LiveExecution,
            KrptExecutionMode.Reconcile, KrptExecutionMode.Propose, KrptExecutionMode.ApprovalRequired,
            KrptExecutionMode.Observe })
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData("", Tenant, "DEBT_REFERENCE_MISSING")]
    [InlineData(DebtRef, "", "TENANT_MISSING")]
    public async Task Unattributable_debt_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDebtDischargeHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDebtDischargeHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task A_debt_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDebtSettlementExecuteHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDebtSettlementExecuteHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryDebtTrigger))]
    public async Task The_raw_debt_identifier_never_reaches_an_audit_or_a_result(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.DoesNotContain(DebtRef, result.Detail!, StringComparison.Ordinal);
        Assert.DoesNotContain(DebtRef, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(DebtRef), result.Detail!, StringComparison.Ordinal);
    }

    /// <summary>
    /// A debt payload naming an amount is the failure that matters here: it would republish
    /// somebody else's arithmetic as KoreNet's own statement of what is owed.
    /// </summary>
    [Theory]
    [InlineData("{\"outstandingBalance\":\"reported\"}", "outstandingBalance")]
    [InlineData("{\"settlementAmount\":\"reported\"}", "settlementAmount")]
    [InlineData("{\"accruedInterest\":\"reported\"}", "accruedInterest")]
    public void A_payload_naming_an_uncomputed_amount_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDebtHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptDebtSettlementExecuteHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"amount\":250000}")]
    [InlineData("{\"nested\":{\"value\":0.075}}")]
    [InlineData("[{\"value\":12}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptDebtHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptDebtSettlementExecuteHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_debt_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDebtRegisterHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDebtHandlerBase.AssertNoRawSubject($"{{\"debt\":\"{DebtRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDebtDisputeHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDebtDisputeHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptDebtDischargeHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDebtMatchHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptDebtMatchHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
