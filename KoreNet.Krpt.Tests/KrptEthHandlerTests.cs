using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptEthHandlerTests
{
    private const string Tenant = "9b21f7ac-04de-4c65-83f1-7ae6120db594";
    private const string Source = "korenet-chain-index-0";

    // Transaction-hash shaped, so DescribeShape reports the unverified-shape case the guard exists for.
    private const string ChainRef = "0x3f7c1d9e04ab52681fbd730c8e4a1259d36bf07ea9c485132d70bc6a8f1e4d25";

    private sealed class Sink : IKrptEthAuditSink
    {
        public List<KrptEthAudit> Events { get; } = [];
        public Func<KrptEthAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptEthAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryEthTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("ETH"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptEthHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptEthHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptEthHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-eth-0001",
        CausationId = "cause-eth-0001",
        IdempotencyKey = "idem-eth-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = ChainRef,
        ExternalSystemReferences = [ChainRef, "eth-batch-2"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_eth_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("ETH").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptEthHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryEthTrigger))]
    public async Task A_sourced_observation_is_recorded_and_nothing_is_verified_on_chain(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("CHAIN_OBSERVATION_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "onChainVerified", "chainQueriedByHandler",
            "confirmationsCountedByHandler", "contractVerifiedByHandler", "settlementAuthorityClaimed",
            "financialStateChanged", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The reference is PUBLIC and IS the evidence, so unlike the other families it is published
    /// verbatim - but never without onChainVerified=false and a shape that says "unverified".
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryEthTrigger))]
    public async Task The_chain_reference_is_published_verbatim_but_marked_unverified(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal(ChainRef, detail.GetProperty("chainReference").GetString());
        Assert.Equal("transaction-hash-shaped-unverified", detail.GetProperty("referenceShape").GetString());
        Assert.False(detail.GetProperty("onChainVerified").GetBoolean());
        Assert.Equal(ChainRef, sink.Events.Single().ChainReference);
    }

    [Theory]
    [MemberData(nameof(EveryEthTrigger))]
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
    /// Half this domain declares OBSERVE and half declares VALIDATE. The OBSERVE half refuses its
    /// own declared mode; driven off the catalog so the split is measured, not assumed.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryEthTrigger))]
    public async Task A_trigger_declaring_observe_refuses_its_own_mode(string triggerId)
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

        Assert.False(result.Executed, $"{triggerId} accepted its declared {spec.Mode}");
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>Guards the split above: if the catalog changed, the test would silently weaken.</summary>
    [Fact]
    public void Four_eth_triggers_declare_validate_and_four_declare_observe()
    {
        var byMode = Registry().InDomain("ETH").ToLookup(s => s.Mode);

        Assert.Equal(4, byMode[KrptExecutionMode.Validate].Count());
        Assert.Equal(4, byMode[KrptExecutionMode.Observe].Count());
    }

    [Theory]
    [InlineData("", Tenant, "CHAIN_REFERENCE_MISSING")]
    [InlineData(ChainRef, "", "TENANT_MISSING")]
    public async Task Unattributable_observations_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptEthTxConfirmedHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptEthTxConfirmedHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_observation_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptEthTxFinalizedHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptEthTxFinalizedHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    /// <summary>
    /// The catalog scopes this domain to a verification adapter: an explorer is evidence, never
    /// settlement authority.
    /// </summary>
    [Theory]
    [InlineData("{\"settled\":\"reported\"}", "settled")]
    [InlineData("{\"finality\":\"reported\"}", "finality")]
    [InlineData("{\"irreversible\":\"reported\"}", "irreversible")]
    [InlineData("{\"settlementAuthority\":\"reported\"}", "settlementAuthority")]
    public void A_payload_asserting_settlement_finality_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptEthHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptEthTxFinalizedHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
        Assert.Contains("settlement authority", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"confirmations\":\"reported\"}", "confirmations")]
    [InlineData("{\"blockNumber\":\"reported\"}", "blockNumber")]
    [InlineData("{\"gasUsed\":\"reported\"}", "gasUsed")]
    public void A_payload_naming_an_unread_chain_figure_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptEthHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptEthTxDetectedHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    /// <summary>A block number is just a number, which is the other reason numbers are refused.</summary>
    [Theory]
    [InlineData("{\"value\":19457231}")]
    [InlineData("{\"nested\":{\"value\":12}}")]
    [InlineData("[{\"value\":0.05}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptEthHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptEthEventDetectedHandler.Id));
    }

    /// <summary>
    /// The historical defect this domain exists to avoid: a local digest stored under a field named
    /// tx_hash, indistinguishable from a real anchor.
    /// </summary>
    [Theory]
    [InlineData("{\"tx_hash\":\"0xabc\"}")]
    [InlineData("{\"transactionHash\":\"0xabc\"}")]
    [InlineData("{\"anchorHash\":\"0xabc\"}")]
    public void A_payload_using_anchor_claiming_vocabulary_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptChainEvidence.AssertMakesNoAnchorClaim(payload, KrptEthTxConfirmedHandler.Id));

        Assert.Contains("chainReference", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_echoing_the_raw_actor_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptEthContractVerifiedHandler.Id, out var spec));
        var envelope = Envelope(spec) with { ActorId = "eth-operator-za-51c7f0b9d3" };

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptEthHandlerBase.AssertNoRawActor($"{{\"operator\":\"{envelope.ActorId}\"}}", envelope));

        Assert.Contains("ActorId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptEthEventVerifiedHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptEthEventVerifiedHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptEthEventDetectedHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptEthTxFailedHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptEthTxFailedHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
