using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptKoreUpHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "koreup-wallet-core-0";
    private const string AccountRef = "koreup-acct-za-7c41e0b9d2";

    private sealed class Sink : IKrptKoreUpAuditSink
    {
        public List<KrptKoreUpAudit> Events { get; } = [];
        public Func<KrptKoreUpAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptKoreUpAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryKoreUpTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("KOREUP"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptKoreUpHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptKoreUpHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptKoreUpHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-koreup-0001",
        CausationId = "cause-koreup-0001",
        IdempotencyKey = "idem-koreup-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = AccountRef,
        ExternalSystemReferences = [AccountRef, "wallet-batch-11"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_koreup_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("KOREUP").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptKoreUpHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryKoreUpTrigger))]
    public async Task A_sourced_wallet_event_is_recorded_and_no_money_moves(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("KOREUP_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "accountCreatedByHandler", "identityBoundByHandler",
            "balanceUpdatedByHandler", "balanceVerified", "paymentExecutedByHandler",
            "payoutExecutedByHandler", "refundIssuedByHandler", "accountSuspendedByHandler",
            "accountRestoredByHandler", "financialStateChanged", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// PAYMENT and PAYOUT are MAKER_CHECKER and APPROVAL_REQUIRED at CRITICAL risk. Nothing here
    /// pays anyone, so the mode each trigger declares is exactly the one it must refuse.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryKoreUpTrigger))]
    public async Task The_declared_execution_mode_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in new[] { KrptExecutionMode.ApprovalRequired, KrptExecutionMode.ControlledExecution,
            KrptExecutionMode.LiveExecution, KrptExecutionMode.EmergencyStop, KrptExecutionMode.Observe })
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData("", Tenant, "ACCOUNT_REFERENCE_MISSING")]
    [InlineData(AccountRef, "", "TENANT_MISSING")]
    public async Task Unattributable_wallet_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptKoreUpPayoutHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptKoreUpPayoutHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task A_wallet_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptKoreUpSuspendHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptKoreUpSuspendHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryKoreUpTrigger))]
    public async Task The_raw_account_identifier_never_reaches_an_audit_or_a_result(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.DoesNotContain(AccountRef, result.Detail!, StringComparison.Ordinal);
        Assert.DoesNotContain(AccountRef, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(AccountRef), result.Detail!, StringComparison.Ordinal);
    }

    /// <summary>
    /// BALANCE_UPDATE is the sharpest edge: publishing a figure would state what a person holds,
    /// which is a different claim from recording that a balance was reported.
    /// </summary>
    [Theory]
    [InlineData("{\"availableBalance\":\"reported\"}", "availableBalance")]
    [InlineData("{\"payoutAmount\":\"reported\"}", "payoutAmount")]
    [InlineData("{\"fee\":\"reported\"}", "fee")]
    public void A_payload_naming_an_unread_wallet_figure_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptKoreUpHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptKoreUpBalanceUpdateHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"value\":1250}")]
    [InlineData("{\"nested\":{\"value\":0.01}}")]
    [InlineData("[{\"value\":9}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptKoreUpHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptKoreUpBalanceUpdateHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_account_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptKoreUpRegisterHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptKoreUpHandlerBase.AssertNoRawSubject($"{{\"account\":\"{AccountRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptKoreUpRestoreHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptKoreUpRestoreHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptKoreUpSuspendHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptKoreUpDisputeHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptKoreUpDisputeHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
