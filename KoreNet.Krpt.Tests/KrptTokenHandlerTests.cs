using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// TOKEN is the domain that decides how much of an instrument exists. Its declared invariants -
/// TOTAL_MINTED - TOTAL_BURNED = CURRENT_SUPPLY, and for backed instruments
/// CURRENT_SUPPLY &lt;= VERIFIED_BACKING * AUTHORIZED_RATIO - are arithmetic over bound mint/burn
/// history and independently verified backing, none of which a leaf project can read. So these
/// tests pin the non-assertion, not the arithmetic: no handler may report a supply, an amount or
/// a backing figure, and MINT_EXECUTED must record that a mint was reported without claiming one
/// happened here.
/// </summary>
public sealed class KrptTokenHandlerTests
{
    private const string Domain = "TOKEN";
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "koretoken-registry-0";
    private const string TokenRef = "KORE-TOKEN-REGISTRY-ENTRY";
    private const string ChainShapedRef =
        "0x9f2c4a176b834d219e550ac7134bb8104f7d3c62a1b08e95cd47206f3ab1e8d4";

    private sealed class Sink : IKrptTokenAuditSink
    {
        public List<KrptTokenAudit> Events { get; } = [];
        public Func<KrptTokenAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptTokenAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryTokenTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain(Domain))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptTokenHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptTokenHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptTokenHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-token-0001",
        CausationId = "cause-token-0001",
        IdempotencyKey = "idem-token-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = TokenRef,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    /// <summary>Any JSON number is a quantity claim; the payload carries strings and booleans only.</summary>
    private static void AssertCarriesNoNumber(string json, string what)
    {
        using var document = JsonDocument.Parse(json);
        Walk(document.RootElement);

        void Walk(JsonElement element)
        {
            switch (element.ValueKind)
            {
                case JsonValueKind.Number:
                    Assert.Fail($"{what} carries the numeric value {element.GetRawText()}; nothing in " +
                                "the envelope substantiates a token amount, supply or backing figure.");
                    break;
                case JsonValueKind.Object:
                    foreach (var property in element.EnumerateObject())
                    {
                        Walk(property.Value);
                    }

                    break;
                case JsonValueKind.Array:
                    foreach (var item in element.EnumerateArray())
                    {
                        Walk(item);
                    }

                    break;
            }
        }
    }

    [Fact]
    public void Every_catalog_token_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain(Domain).Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptTokenHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(15, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryTokenTrigger))]
    public async Task A_well_formed_token_event_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("TOKEN_EVENT_RECORDED", audit.Status);
        Assert.Equal(triggerId, audit.TriggerId);
        Assert.Equal(Tenant, audit.OrganizationId);
        Assert.Equal(Source, audit.SourceSystem);
        Assert.StartsWith("krpt.token.", audit.EventType, StringComparison.Ordinal);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The whole point of the domain is supply, so the handler must be explicit that it changed
    /// none of it. MINT_EXECUTED is the dangerous one: it reports a mint someone else performed.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryTokenTrigger))]
    public async Task No_handler_claims_supply_changed_or_verified(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        foreach (var claim in new[]
                 {
                     "tokenSupplyChangedByHandler", "mintedByHandler", "burnedByHandler",
                     "supplyVerifiedByHandler", "backingVerifiedByHandler", "financialStateChanged",
                     "externalAuthorityVerified", "onChainVerified",
                 })
        {
            Assert.Contains($"\"{claim}\":false", result.Detail);
            Assert.DoesNotContain($"\"{claim}\":true", result.Detail);
        }

        Assert.Contains($"\"reportedBy\":\"{Source}\"", result.Detail);
    }

    /// <summary>
    /// No figure may appear anywhere: a number in a token payload reads as an amount, and nothing
    /// in the envelope establishes one. Field names that would imply a quantity are banned too.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryTokenTrigger))]
    public async Task No_amount_supply_or_backing_figure_is_emitted(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        var auditJson = JsonSerializer.Serialize(sink.Events);
        AssertCarriesNoNumber(result.Detail!, $"{triggerId} detail");
        AssertCarriesNoNumber(auditJson, $"{triggerId} audit");
        foreach (var banned in new[]
                 {
                     "amount", "quantity", "totalSupply", "total_supply", "currentSupply",
                     "current_supply", "totalMinted", "totalBurned", "balance", "backingAmount",
                     "verifiedBacking", "authorizedRatio",
                 })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", auditJson, StringComparison.OrdinalIgnoreCase);
        }
    }

    /// <summary>
    /// A token reference can be chain-shaped. Shape is described, never asserted as an anchor -
    /// a local digest hex-encodes identically to a real transaction hash.
    /// </summary>
    [Fact]
    public async Task A_chain_shaped_token_reference_is_described_by_shape_only()
    {
        var registry = Registry();
        var spec = registry.Get(KrptTokenMintExecutedHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = ChainShapedRef });

        Assert.True(result.Executed);
        Assert.Contains("transaction-hash-shaped-unverified", result.Detail);
        Assert.Equal("transaction-hash-shaped-unverified", Assert.Single(sink.Events).ReferenceShape);
        foreach (var banned in new[] { "txHash", "tx_hash", "transactionHash", "anchorHash" })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", JsonSerializer.Serialize(sink.Events),
                StringComparison.OrdinalIgnoreCase);
        }
    }

    [Theory]
    [InlineData(null, Tenant, Source, "TOKEN_REFERENCE_MISSING")]
    [InlineData(TokenRef, null, Source, "TENANT_MISSING")]
    [InlineData(TokenRef, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unidentified_token_event_is_refused_and_still_audited(
        string? reference, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptTokenMintExecutedHandler.Id);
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
    [MemberData(nameof(EveryTokenTrigger))]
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
    [MemberData(nameof(EveryTokenTrigger))]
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
    /// No handler in this domain actuates, so no execution mode beyond Validate is accepted -
    /// including the PROPOSE, APPROVAL_REQUIRED, CONTROLLED_EXECUTION and RECONCILE modes the
    /// catalog itself declares for these triggers.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    public async Task An_actuating_mode_is_never_authorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var sink = new Sink();

        foreach (var spec in registry.InDomain(Domain))
        {
            var result = await Handler(spec.Id, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, spec.Id);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptTokenSupplyReconciliationHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Token audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_token_triggers_are_reachable_through_the_dispatcher()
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
    /// The gated triggers are the ones that would change supply or release backing. They must stay
    /// unreachable without an approval gate even though every handler is registered - so the
    /// refusal has to be NotAuthorized, never NotImplemented, which would read as a missing
    /// handler rather than a control doing its job.
    /// </summary>
    [Fact]
    public async Task Gated_token_triggers_are_refused_without_an_approval_gate()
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
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
            Assert.True(dispatcher.HasHandler(spec.Id), spec.Id);
        }

        Assert.Empty(sink.Events);
    }
}
