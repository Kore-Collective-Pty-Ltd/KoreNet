using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptChainHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "korechain-besu-0";
    private const string ChainRef = "0x9f2c4a176b834d219e550ac7134bb8104f7d3c62a1b08e95cd47206f3ab1e8d4";

    private sealed class Sink : IKrptChainAuditSink
    {
        public List<KrptChainAudit> Events { get; } = [];
        public Func<KrptChainAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptChainAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryChainTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("CHAIN"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptChainHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptChainHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptChainHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-chain-0001",
        CausationId = "cause-chain-0001",
        IdempotencyKey = "idem-chain-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = ChainRef,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_chain_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("CHAIN").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptChainHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryChainTrigger))]
    public async Task A_well_formed_observation_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        Assert.Equal("CHAIN_OBSERVATION_RECORDED", Assert.Single(sink.Events).Status);
    }

    /// <summary>
    /// A local HMAC digest hex-encodes identically to a real transaction hash; KoreNet stored one
    /// in a field called tx_hash for a long time, which is why anchoring was believed to work.
    /// No handler may use that vocabulary or claim verification it cannot perform.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryChainTrigger))]
    public async Task No_handler_claims_an_unverified_reference_is_anchored(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.Contains("\"onChainVerified\":false", result.Detail);
        Assert.Contains("\"finalityVerifiedByHandler\":false", result.Detail);
        Assert.Contains("\"financialStateChanged\":false", result.Detail);
        Assert.Contains("transaction-hash-shaped-unverified", result.Detail);
        foreach (var banned in new[] { "txHash", "tx_hash", "transactionHash", "anchorHash" })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", JsonSerializer.Serialize(sink.Events),
                StringComparison.OrdinalIgnoreCase);
        }
    }

    [Fact]
    public void The_shape_check_does_not_treat_shape_as_proof()
    {
        Assert.True(KrptChainEvidence.LooksLikeTransactionHash(ChainRef));
        Assert.Equal("transaction-hash-shaped-unverified", KrptChainEvidence.DescribeShape(ChainRef));
        Assert.Equal("other", KrptChainEvidence.DescribeShape("batch-42"));
        Assert.Equal("absent", KrptChainEvidence.DescribeShape(null));
        // One hex digit short: shape is exact, not approximate.
        Assert.False(KrptChainEvidence.LooksLikeTransactionHash(ChainRef[..^1]));
    }

    [Fact]
    public void An_anchor_claiming_field_name_is_refused()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptChainEvidence.AssertMakesNoAnchorClaim(
                $$"""{"txHash":"{{ChainRef}}"}""", "KRPT.CHAIN.TRANSACTION_FINALIZED"));

        Assert.Contains("txHash", error.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("chainReference", error.Message, StringComparison.Ordinal);
        Assert.Contains("KRPT.CHAIN.TRANSACTION_FINALIZED", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(null, Tenant, Source, "CHAIN_REFERENCE_MISSING")]
    [InlineData(ChainRef, null, Source, "TENANT_MISSING")]
    [InlineData(ChainRef, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_observation_is_refused_and_still_audited(
        string? reference, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptChainTransactionFinalizedHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = reference, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryChainTrigger))]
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
    [MemberData(nameof(EveryChainTrigger))]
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

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptChainProofVerifiedHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Chain audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_chain_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("CHAIN"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        foreach (var spec in registry.InDomain("CHAIN").Where(s => !s.IsGated))
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }
}
