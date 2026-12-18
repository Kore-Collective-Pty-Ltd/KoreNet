using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptBridgeHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "korebridge-relayer-0";
    private const string BridgeRef = "0x41d7be0c9a6f35128e4a7b02cd916f8375ea1c4b60d9382fa5c7e1b04936da28";

    private sealed class Sink : IKrptBridgeAuditSink
    {
        public List<KrptBridgeAudit> Events { get; } = [];
        public Func<KrptBridgeAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptBridgeAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryBridgeTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("BRIDGE"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptBridgeHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptBridgeHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptBridgeHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-bridge-0001",
        CausationId = "cause-bridge-0001",
        IdempotencyKey = "idem-bridge-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = BridgeRef,
        ExternalSystemReferences = [BridgeRef, "relayer-batch-42"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_bridge_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("BRIDGE").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptBridgeHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryBridgeTrigger))]
    public async Task A_well_formed_bridge_report_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("BRIDGE_EVENT_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.StartsWith("krpt.bridge.", audit.EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// A bridge asserts value moved between two chains. Confirming that needs BOTH chains read,
    /// which a leaf project cannot do - and KoreNet has stored a local HMAC digest in a field
    /// called tx_hash before, which is indistinguishable from a real anchor at a glance. So no
    /// handler may claim either side is verified, name a field that asserts an anchor, or emit a
    /// transfer amount that would read as a settled quantity.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryBridgeTrigger))]
    public async Task No_handler_claims_either_chain_was_verified(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        var audited = JsonSerializer.Serialize(sink.Events);
        foreach (var claim in new[]
                 {
                     "valueMovedByHandler", "sourceChainVerified", "destinationChainVerified",
                     "custodyChangedByHandler", "financialStateChanged", "externalAuthorityVerified",
                 })
        {
            Assert.Contains($"\"{claim}\":false", result.Detail);
            Assert.DoesNotContain($"\"{claim}\":true", result.Detail, StringComparison.OrdinalIgnoreCase);
        }

        foreach (var banned in new[]
                 {
                     "txHash", "tx_hash", "transactionHash", "transaction_hash", "anchorHash", "anchor_hash",
                 })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", audited, StringComparison.OrdinalIgnoreCase);
        }

        foreach (var amount in new[] { "amount", "quantity", "value\":" })
        {
            Assert.DoesNotContain(amount, result.Detail, StringComparison.OrdinalIgnoreCase);
        }

        // The hash-shaped external reference is described by shape, never echoed as a value that
        // could be read as a confirmed anchor.
        Assert.Contains("transaction-hash-shaped-unverified", result.Detail);
        Assert.Contains("\"other\"", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryBridgeTrigger))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { DataClassification = "INTERNAL" });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryBridgeTrigger))]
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
    /// The catalog declares TRANSFER.LOCK/MINT/BURN/RELEASE as CONTROLLED_EXECUTION commands and
    /// REGISTER as APPROVAL_REQUIRED. No KRPT handler in this repository actuates, so asking for
    /// an actuating mode is refused as unauthorized rather than honoured.
    /// </summary>
    [Theory]
    [InlineData("KRPT.BRIDGE.TRANSFER.LOCK", KrptExecutionMode.ControlledExecution)]
    [InlineData("KRPT.BRIDGE.TRANSFER.MINT", KrptExecutionMode.ControlledExecution)]
    [InlineData("KRPT.BRIDGE.TRANSFER.BURN", KrptExecutionMode.ControlledExecution)]
    [InlineData("KRPT.BRIDGE.TRANSFER.RELEASE", KrptExecutionMode.ControlledExecution)]
    [InlineData("KRPT.BRIDGE.TRANSFER.LOCK", KrptExecutionMode.LiveExecution)]
    [InlineData("KRPT.BRIDGE.REGISTER", KrptExecutionMode.ApprovalRequired)]
    [InlineData("KRPT.BRIDGE.TRANSFER.PROPOSE", KrptExecutionMode.Propose)]
    [InlineData("KRPT.BRIDGE.RECONCILE", KrptExecutionMode.Reconcile)]
    public async Task An_actuating_mode_is_refused_and_nothing_is_actuated(
        string triggerId, KrptExecutionMode mode)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData(null, Tenant, Source, "BRIDGE_REFERENCE_MISSING")]
    [InlineData(BridgeRef, null, Source, "TENANT_MISSING")]
    [InlineData(BridgeRef, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_bridge_report_is_refused_and_still_audited(
        string? reference, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptBridgeTransferLockHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = reference, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptBridgeTransferCompleteHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Bridge audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_bridge_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("BRIDGE"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var ungated = registry.InDomain("BRIDGE").Where(s => !s.IsGated).ToArray();
        // TRANSFER.VALIDATE is SERVICE/VALIDATE. An empty set would let this pass vacuously.
        Assert.NotEmpty(ungated);
        Assert.Contains(KrptBridgeTransferValidateHandler.Id, ungated.Select(s => s.Id));

        foreach (var spec in ungated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }

    /// <summary>
    /// The maker-checker triggers must not be reachable without an approval gate, whatever the
    /// handler would have recorded.
    /// </summary>
    [Fact]
    public async Task Gated_bridge_triggers_are_not_reachable_without_approval()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("BRIDGE"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var gated = registry.InDomain("BRIDGE").Where(s => s.IsGated).ToArray();
        Assert.Contains(KrptBridgeTransferLockHandler.Id, gated.Select(s => s.Id));

        foreach (var spec in gated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.False(result.Executed, spec.Id);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        }

        Assert.Empty(sink.Events);
    }
}
