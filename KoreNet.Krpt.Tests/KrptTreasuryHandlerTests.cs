using System.Text.Json;
using System.Text.RegularExpressions;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// TREASURY is the domain where a fabricated figure becomes a balance sheet. KoreNet has carried
/// seeded placeholder nostro balances that were presented as real holdings, so these tests pin
/// the non-assertion rather than any arithmetic: no handler mints, allocates, verifies a reserve
/// or reconciles, and none republishes a number it cannot substantiate.
/// </summary>
public sealed class KrptTreasuryHandlerTests
{
    private const string Domain = "TREASURY";
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "koretreasury-account-register-0";
    private const string Reference = "TREASURY-ACCT-0001";

    /// <summary>
    /// A property whose value begins as a number. No accepted treasury payload may carry one. The
    /// property name's closing quote is required so a timestamp's `T12:34:56` is not a false hit.
    /// </summary>
    private static readonly Regex NumericJsonValue =
        new("\"\\s*:\\s*-?\\d", RegexOptions.None, TimeSpan.FromSeconds(1));

    private sealed class Sink : IKrptTreasuryAuditSink
    {
        public List<KrptTreasuryAudit> Events { get; } = [];
        public Func<KrptTreasuryAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptTreasuryAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryTreasuryTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain(Domain))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptTreasuryHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptTreasuryHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptTreasuryHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-treasury-0001",
        CausationId = "cause-treasury-0001",
        IdempotencyKey = "idem-treasury-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Reference,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_treasury_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain(Domain).Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptTreasuryHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, implemented);
    }

    [Fact]
    public void The_shared_base_declares_no_canonical_identity_of_its_own()
    {
        Assert.True(typeof(KrptTreasuryHandlerBase).IsAbstract);
        Assert.Null(typeof(KrptTreasuryHandlerBase).GetField("Id"));
    }

    [Theory]
    [MemberData(nameof(EveryTreasuryTrigger))]
    public async Task A_well_formed_report_is_recorded_and_audited(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("TREASURY_EVENT_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.StartsWith("krpt.treasury.", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(Source, audit.SourceSystem);
        Assert.Equal(Reference, audit.TreasuryReference);
        Assert.Equal(triggerId, audit.TriggerId);
    }

    /// <summary>
    /// The critical rule. A handler with no custody connector, no ledger and no reserve
    /// attestation client may report only that something was said, and by whom. Seeded balances
    /// became "holdings" in this repository precisely because a figure was republished without
    /// anything behind it.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryTreasuryTrigger))]
    public async Task No_handler_claims_value_moved_or_was_verified(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        foreach (var claim in new[]
                 {
                     "mintedByHandler", "allocatedByHandler", "reserveVerifiedByHandler",
                     "balanceVerifiedByHandler", "reconciledByHandler", "financialStateChanged",
                     "externalAuthorityVerified", "reserveBackingVerifiedByHandler",
                     "supplyLimitVerifiedByHandler", "oracleQuorumVerifiedByHandler",
                     "approvalVerifiedByHandler", "onChainVerified",
                 })
        {
            Assert.Contains($"\"{claim}\":false", result.Detail);
            Assert.DoesNotContain($"\"{claim}\":true", result.Detail);
        }

        Assert.Contains($"\"reportedBy\":\"{Source}\"", result.Detail);
    }

    /// <summary>
    /// No figure reaches the result or the bus. A balance snapshot records that a snapshot was
    /// reported and by which source system; the number itself is the caller's claim, not KoreNet's.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryTreasuryTrigger))]
    public async Task No_balance_reserve_or_allocation_figure_is_emitted(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));
        var audited = JsonSerializer.Serialize(sink.Events);

        Assert.DoesNotMatch(NumericJsonValue, result.Detail!);
        Assert.DoesNotMatch(NumericJsonValue, audited);
        foreach (var banned in new[]
                 {
                     "amount", "balance", "reserveAmount", "reserveBalance", "mintedAmount",
                     "allocationAmount", "availableBalance", "quantity", "supply", "totalSupply",
                     "notional", "txHash", "transactionHash",
                 })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", audited, StringComparison.OrdinalIgnoreCase);
        }
    }

    [Fact]
    public void A_value_claiming_payload_is_refused_before_it_is_published()
    {
        var named = Assert.Throws<InvalidOperationException>(() =>
            KrptTreasuryEvidence.AssertMakesNoValueClaim(
                """{"reserveBalance":"unknown"}""", KrptTreasuryReserveVerifyHandler.Id));
        Assert.Contains("reservebalance", named.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains(KrptTreasuryReserveVerifyHandler.Id, named.Message, StringComparison.Ordinal);

        var numeric = Assert.Throws<InvalidOperationException>(() =>
            KrptTreasuryEvidence.AssertMakesNoValueClaim(
                """{"reportedFigure":29900000}""", KrptTreasuryBalanceSnapshotHandler.Id));
        Assert.Contains("numeric value", numeric.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(null, Tenant, Source, "TREASURY_REFERENCE_MISSING")]
    [InlineData(Reference, null, Source, "TENANT_MISSING")]
    [InlineData(Reference, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_report_is_refused_and_still_audited(
        string? reference, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptTreasuryMintExecuteHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = reference, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Theory]
    [MemberData(nameof(EveryTreasuryTrigger))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { AuditClassification = "OPERATIONAL" });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryTreasuryTrigger))]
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
    /// No handler in this domain actuates, so the trigger's own declared mode is refused too:
    /// MINT.EXECUTE is CONTROLLED_EXECUTION in the catalog and still mints nothing here.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.Mirror)]
    public async Task An_actuating_mode_is_never_authorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(KrptTreasuryMintExecuteHandler.Id);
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
        var spec = registry.Get(KrptTreasuryMintReconcileHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Treasury audit delivery unconfirmed.", error.Message);
    }

    /// <summary>
    /// The domain invariant requires oracle quorum before minting. Nothing here satisfies it, so
    /// the catalog must keep MINT.AUTHORIZE behind a quorum and the dispatcher must keep refusing
    /// it. A drift to SERVICE would make the invariant unenforceable without changing any code.
    /// </summary>
    [Fact]
    public async Task Mint_authorization_remains_quorum_gated()
    {
        var registry = Registry();
        var spec = registry.Get(KrptTreasuryMintAuthorizeHandler.Id);

        Assert.Equal(KrptAuthorization.Quorum, spec.Authorization);
        Assert.True(spec.IsGated);

        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        dispatcher.Register(Handler(spec.Id, registry, sink));

        var result = await dispatcher.DispatchAsync(Envelope(spec));

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task Ungated_treasury_triggers_are_reachable_through_the_dispatcher()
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
    /// The gated triggers are the ones that would create or move value. They must stay
    /// unreachable without an approval gate even though every handler is registered.
    /// </summary>
    [Fact]
    public async Task Gated_treasury_triggers_are_refused_without_an_approval_gate()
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
