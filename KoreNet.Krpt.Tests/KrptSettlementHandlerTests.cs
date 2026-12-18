using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// SETTLEMENT is the domain where a fabricated reference becomes a believed payment.
/// NostroReconSettlementOrchestrator.GenerateTransactionHash() returned a local HMACSHA256
/// digest as "0x" + hex and stored it in a field called tx_hash, indistinguishable from a real
/// chain anchor - which is why settlement anchoring was believed to work while no settlement
/// hash had ever reached the chain. These tests pin the non-assertion rather than any
/// settlement logic: no handler settles, confirms finality, reconciles or reverses, and none
/// republishes a figure or a reference it cannot substantiate.
/// </summary>
public sealed class KrptSettlementHandlerTests
{
    private const string Domain = "SETTLEMENT";
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "koresettle-uetr-register-0";
    private const string Reference = "UETR-97ed4827-7b6f-4f49-9c0a-2f4a0c6b5e11";

    /// <summary>The exact shape the incident produced: a local digest, hex-encoded.</summary>
    private const string DigestShapedReference =
        "0x9f2c4a176b834d219e550ac7134bb8104f7d3c62a1b08e95cd47206f3ab1e8d4";

    /// <summary>Names that would assert settlement, finality, proof or an amount.</summary>
    private static readonly string[] BannedFieldNames =
    [
        "amount", "settledAmount", "settlement_amount", "creditedAmount", "balance", "value",
        "txHash", "tx_hash", "transactionHash", "anchorHash", "settlementHash", "settlementProof",
        "bankConfirmation", "proofOfPayment", "finality", "finalized",
    ];

    private sealed class Sink : IKrptSettlementAuditSink
    {
        public List<KrptSettlementAudit> Events { get; } = [];
        public Func<KrptSettlementAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptSettlementAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EverySettlementTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain(Domain))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptSettlementHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptSettlementHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptSettlementHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-settlement-0001",
        CausationId = "cause-settlement-0001",
        IdempotencyKey = "idem-settlement-0001",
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

    /// <summary>Structural: a figure is a JSON number, whatever the property is called.</summary>
    private static void AssertNoJsonNumber(string payload)
    {
        using var document = JsonDocument.Parse(payload);
        AssertNoJsonNumber(document.RootElement);
    }

    private static void AssertNoJsonNumber(JsonElement element)
    {
        Assert.NotEqual(JsonValueKind.Number, element.ValueKind);
        if (element.ValueKind == JsonValueKind.Object)
        {
            foreach (var property in element.EnumerateObject())
            {
                AssertNoJsonNumber(property.Value);
            }
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
            {
                AssertNoJsonNumber(item);
            }
        }
    }

    [Fact]
    public void Every_catalog_settlement_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain(Domain).Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptSettlementHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Fact]
    public void The_shared_base_declares_no_canonical_identity_of_its_own()
    {
        Assert.True(typeof(KrptSettlementHandlerBase).IsAbstract);
        Assert.Null(typeof(KrptSettlementHandlerBase).GetField("Id"));
    }

    [Theory]
    [MemberData(nameof(EverySettlementTrigger))]
    public async Task A_well_formed_report_is_recorded_and_audited(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("SETTLEMENT_TRANSITION_RECORDED", audit.Status);
        Assert.StartsWith("krpt.settlement.", audit.EventType, StringComparison.Ordinal);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(triggerId, audit.TriggerId);
        Assert.Equal(Reference, audit.SettlementReference);
        Assert.Equal(Source, audit.SourceSystem);
        Assert.Equal(Tenant, audit.OrganizationId);
    }

    /// <summary>
    /// The critical rule. A handler with no bank connector, no ledger and no chain client may
    /// report only that a transition was claimed, and by whom. Storing a locally computed digest
    /// under settlement vocabulary is what made an unanchored settlement look confirmed here.
    /// </summary>
    [Theory]
    [MemberData(nameof(EverySettlementTrigger))]
    public async Task No_handler_claims_settlement_finality_or_an_amount(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        var detail = Assert.IsType<string>(result.Detail);
        var serializedAudit = JsonSerializer.Serialize(sink.Events);
        foreach (var claim in new[]
                 {
                     "\"settledByHandler\":false", "\"finalityVerifiedByHandler\":false",
                     "\"onChainVerified\":false", "\"bankConfirmationVerified\":false",
                     "\"financialStateChanged\":false", "\"externalAuthorityVerified\":false",
                     "\"reconciledByHandler\":false", "\"reversedByHandler\":false",
                 })
        {
            Assert.Contains(claim, detail, StringComparison.Ordinal);
        }

        foreach (var banned in BannedFieldNames)
        {
            Assert.DoesNotContain($"\"{banned}\"", detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", serializedAudit, StringComparison.OrdinalIgnoreCase);
        }

        AssertNoJsonNumber(detail);
        AssertNoJsonNumber(serializedAudit);
    }

    /// <summary>
    /// The incident's exact input: a hex digest that looks like a chain anchor. It must be
    /// described by shape and never reported as verified, on any trigger including SETTLED.
    /// </summary>
    [Fact]
    public async Task A_digest_shaped_reference_is_described_by_shape_and_never_as_an_anchor()
    {
        var registry = Registry();
        var spec = registry.Get(KrptSettlementSettledHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = DigestShapedReference });

        Assert.True(result.Executed);
        Assert.Contains("transaction-hash-shaped-unverified", result.Detail, StringComparison.Ordinal);
        Assert.Contains("\"onChainVerified\":false", result.Detail, StringComparison.Ordinal);
        Assert.Equal("transaction-hash-shaped-unverified", Assert.Single(sink.Events).ReferenceShape);
    }

    [Fact]
    public void A_settlement_claiming_field_name_or_a_figure_is_refused_before_emission()
    {
        var named = Assert.Throws<InvalidOperationException>(() =>
            KrptSettlementEvidence.AssertMakesNoSettlementClaim(
                """{"settledAmount":"1000.00"}""", KrptSettlementSettledHandler.Id));
        Assert.Contains("settledamount", named.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains(KrptSettlementSettledHandler.Id, named.Message, StringComparison.Ordinal);

        var numeric = Assert.Throws<InvalidOperationException>(() =>
            KrptSettlementEvidence.AssertMakesNoSettlementClaim(
                """{"reportedFigure":1000.00}""", KrptSettlementSettledHandler.Id));
        Assert.Contains("numeric value", numeric.Message, StringComparison.Ordinal);

        // A nested figure is still a figure: the check walks the parsed document.
        Assert.Throws<InvalidOperationException>(() =>
            KrptSettlementEvidence.AssertMakesNoSettlementClaim(
                """{"outer":{"inner":[1]}}""", KrptSettlementSettledHandler.Id));
    }

    [Theory]
    [InlineData(null, Tenant, Source, "SETTLEMENT_REFERENCE_MISSING")]
    [InlineData(Reference, null, Source, "TENANT_MISSING")]
    [InlineData(Reference, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_transition_is_refused_and_still_audited(
        string? reference, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptSettlementSettledHandler.Id);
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
    [MemberData(nameof(EverySettlementTrigger))]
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

    /// <summary>
    /// SETTLED is the one trigger the catalog raises to EXTERNAL_VERIFIED_FACT. A caller that
    /// downgrades the boundary to INTERNAL_TRUTH is contradicting the declared evidence tier.
    /// </summary>
    [Fact]
    public async Task The_settled_evidence_boundary_cannot_be_downgraded_by_the_caller()
    {
        var registry = Registry();
        var spec = registry.Get(KrptSettlementSettledHandler.Id);
        Assert.Equal(KrptBoundary.ExternalVerifiedFact, spec.Boundary);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Boundary = KrptBoundary.InternalTruth });

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EverySettlementTrigger))]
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
    /// No handler in this domain actuates, so the trigger's own declared mode is refused too:
    /// RECONCILED is RECONCILE in the catalog and still reconciles nothing here.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    public async Task An_actuating_mode_is_never_authorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(KrptSettlementReconciledHandler.Id);
        Assert.Equal(KrptExecutionMode.Reconcile, spec.Mode);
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
        var spec = registry.Get(KrptSettlementSettledHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Settlement audit delivery unconfirmed.", error.Message);
    }

    /// <summary>
    /// A cancelled caller is not an audit outage. Collapsing the two would let host scheduling
    /// present a working bus as a broken one, and vice versa.
    /// </summary>
    [Fact]
    public async Task Caller_cancellation_is_reported_as_cancellation_not_as_a_delivery_failure()
    {
        var registry = Registry();
        var spec = registry.Get(KrptSettlementDisputedHandler.Id);
        var entered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        using var caller = new CancellationTokenSource();
        var sink = new Sink
        {
            OnPublish = async (_, token) =>
            {
                entered.TrySetResult();
                await Task.Delay(Timeout.Infinite, token);
            },
        };

        var operation = Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec), caller.Token);
        await entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
        await caller.CancelAsync();

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(
            () => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.Equal("Settlement record cancelled.", error.Message);
    }

    [Fact]
    public async Task Ungated_settlement_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain(Domain))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        // Asserted non-empty so the loop cannot pass by iterating nothing.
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
    /// REVERSED is the transition that would unwind value, so the catalog keeps it behind human
    /// approval. It must stay unreachable without an approval gate even though it is registered:
    /// the refusal has to be NotAuthorized, because NotImplemented would say nobody wrote it.
    /// </summary>
    [Fact]
    public async Task Gated_settlement_triggers_are_refused_without_an_approval_gate()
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
        Assert.Contains(gated, s => s.Id == KrptSettlementReversedHandler.Id);
        foreach (var spec in gated)
        {
            Assert.Equal(KrptAuthorization.HumanApproval, spec.Authorization);
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.False(result.Executed, spec.Id);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        }

        Assert.Empty(sink.Events);
    }
}
