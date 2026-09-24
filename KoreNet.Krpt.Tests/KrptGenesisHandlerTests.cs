using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptGenesisHandlerTests
{
    private const string Tenant = "3f1c9a54-8d2b-4e77-b06a-51c8e9d4f210";
    private const string Source = "korechain-genesis-ceremony-0";

    /// <summary>Shaped like a genesis hash. Shape is not evidence that any genesis was committed.</summary>
    private const string GenesisRef = "0x5b1d0f7c28a34e96bd41c7f0a2e85639d4c70b1a83f629e5470cd12b6a9f38e7";

    private sealed class Sink : IKrptGenesisAuditSink
    {
        public List<KrptGenesisAudit> Events { get; } = [];
        public Func<KrptGenesisAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptGenesisAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryGenesisTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("GENESIS"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptGenesisHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptGenesisHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptGenesisHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-genesis-0001",
        CausationId = "cause-genesis-0001",
        IdempotencyKey = "idem-genesis-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = GenesisRef,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_genesis_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("GENESIS").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptGenesisHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryGenesisTrigger))]
    public async Task A_well_formed_observation_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("GENESIS_OBSERVATION_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.StartsWith("krpt.genesis.", audit.EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The catalog's invariant is "exactly one committed genesis per chain identity". No handler
    /// can check that - this assembly has no chain RPC and no store - so no handler may report
    /// that a genesis was committed, verified as unique, or anchored. A genesis hash hex-encodes
    /// identically to a local digest, which is the confusion that made KoreNet believe settlement
    /// anchoring worked while nothing had ever reached a chain.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryGenesisTrigger))]
    public async Task No_handler_claims_a_genesis_was_committed_or_anchored(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.Contains("\"genesisCommittedByHandler\":false", result.Detail);
        Assert.Contains("\"uniquenessVerifiedByHandler\":false", result.Detail);
        Assert.Contains("\"externalAuthorityVerified\":false", result.Detail);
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
    public void An_anchor_claiming_field_name_is_refused_for_a_genesis_payload()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptChainEvidence.AssertMakesNoAnchorClaim(
                $$"""{"anchorHash":"{{GenesisRef}}"}""", KrptGenesisCommitHandler.Id));

        Assert.Contains("anchorHash", error.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains(KrptGenesisCommitHandler.Id, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(null, Tenant, "GENESIS_REFERENCE_MISSING")]
    [InlineData("", Tenant, "GENESIS_REFERENCE_MISSING")]
    [InlineData(GenesisRef, null, "TENANT_MISSING")]
    public async Task An_unattributed_observation_is_refused_and_still_audited(
        string? reference, string? tenant, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptGenesisCommitHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = reference, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Theory]
    [MemberData(nameof(EveryGenesisTrigger))]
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

    /// <summary>
    /// GENESIS is declared CRITICAL/QUORUM. A caller that downgrades either one is describing a
    /// different control than the catalog declares, so the handler must not accept the envelope.
    /// </summary>
    [Fact]
    public async Task A_downgraded_risk_or_authorization_is_refused()
    {
        var registry = Registry();
        var spec = registry.Get(KrptGenesisAuthorizeHandler.Id);
        Assert.Equal(KrptRisk.Critical, spec.Risk);
        Assert.Equal(KrptAuthorization.Quorum, spec.Authorization);

        foreach (var tampered in new[]
                 {
                     Envelope(spec) with { Risk = KrptRisk.Low },
                     Envelope(spec) with { Authorization = KrptAuthorization.Service },
                     Envelope(spec) with { DataClassification = "INTERNAL" },
                     Envelope(spec) with { Boundary = KrptBoundary.ExternalVerifiedFact },
                 })
        {
            var sink = new Sink();

            var result = await Handler(spec.Id, registry, sink).HandleAsync(tampered);

            Assert.False(result.Executed);
            Assert.Equal("INVALID_METADATA", result.Detail);
            Assert.Empty(sink.Events);
        }
    }

    [Theory]
    [MemberData(nameof(EveryGenesisTrigger))]
    public async Task Observe_mode_resolves_the_handler_but_does_not_run_it(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { ExecutionMode = KrptExecutionMode.Observe });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// No KRPT handler actuates anything. A caller asking for a mode that would commit or
    /// finalize a genesis is refused as unauthorized rather than served.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.Reconcile)]
    public async Task An_execution_mode_is_refused_as_unauthorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(KrptGenesisFinalizeHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_envelope_for_another_trigger_is_refused()
    {
        var registry = Registry();
        var spec = registry.Get(KrptGenesisPrepareHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptGenesisRollbackHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptGenesisVerifyHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Genesis audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Caller_cancellation_is_surfaced_as_cancellation()
    {
        var registry = Registry();
        var spec = registry.Get(KrptGenesisFailHandler.Id);
        using var caller = new CancellationTokenSource();
        var sink = new Sink { OnPublish = (_, ct) => { caller.Cancel(); return Task.Delay(Timeout.Infinite, ct); } };

        await Assert.ThrowsAnyAsync<OperationCanceledException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec), caller.Token));
    }

    /// <summary>
    /// Every GENESIS trigger is declared QUORUM or HUMAN_APPROVAL, so the ungated loop below is
    /// empty by design and proves nothing on its own. What is asserted instead is that each
    /// trigger resolves to a registered handler - so a refusal reads NotAuthorized, the gate
    /// holding - rather than NotImplemented, which would hide a missing handler behind the gate.
    /// </summary>
    [Fact]
    public async Task Genesis_triggers_are_reachable_through_the_dispatcher_behind_their_gate()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry).RegisterGenesisHandlers(registry, sink);
        var specs = registry.InDomain("GENESIS").ToArray();

        Assert.All(specs, spec => Assert.True(dispatcher.HasHandler(spec.Id), spec.Id));
        Assert.All(specs, spec => Assert.DoesNotContain(spec.Id, dispatcher.UnimplementedTriggerIds));

        foreach (var spec in specs.Where(candidate => !candidate.IsGated))
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }

        foreach (var spec in specs.Where(candidate => candidate.IsGated))
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.False(result.Executed, spec.Id);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        }

        // The gate refused before any handler ran, so nothing was recorded.
        Assert.Empty(sink.Events);
    }

    [Fact]
    public void Discovery_registration_covers_every_genesis_handler()
    {
        var discovered = KrptGenesisRegistration.GenesisHandlerTypes()
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var declared = Registry().InDomain("GENESIS").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, discovered);
    }
}
