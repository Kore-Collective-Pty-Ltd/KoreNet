using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptBlock07HandlerTests
{
    private const string Tenant = "5c9a1f74-3b6e-4d02-9a8c-7e15d4b0f632";
    private const string Source = "korenet-block07-register";

    /// <summary>
    /// Deliberately transaction-hash shaped. The BLOCK07 invariant says a record carries a
    /// `hash`, and a register digest hex-encodes identically to a chain transaction hash - so
    /// the accepted path must still report it as unverified rather than as an anchor.
    /// </summary>
    private const string RecordRef = "0x7c1f4b9e2a6d05c38f7b41e9d260a35c8b4f7e1d902a6c53fb8e47d1a0c96235";

    private static readonly string[] EvidenceRefs = ["krpt-evidence://block07/legal-basis/0001"];

    private sealed class Sink : IKrptBlock07AuditSink
    {
        public List<KrptBlock07Audit> Events { get; } = [];
        public Func<KrptBlock07Audit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptBlock07Audit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryBlock07Trigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("BLOCK07"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptBlock07HandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptBlock07HandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptBlock07HandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-block07-0001",
        CausationId = "cause-block07-0001",
        IdempotencyKey = "idem-block07-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = RecordRef,
        EvidenceReferences = EvidenceRefs,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_block07_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("BLOCK07").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptBlock07HandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryBlock07Trigger))]
    public async Task A_well_formed_record_observation_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("BLOCK07_RECORD_OBSERVATION_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.StartsWith("krpt.block07.", audit.EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// BLOCK07 is the append-only extinguishment register: committing or sealing a record is a
    /// legal act. Nothing in KoreNet.Common can perform one, so an accepted observation must say
    /// so explicitly rather than let a downstream consumer infer the register moved.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryBlock07Trigger))]
    public async Task An_accepted_observation_claims_no_register_or_financial_state_change(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.Contains("\"registerAppendedByHandler\":false", result.Detail);
        Assert.Contains("\"recordSealedByHandler\":false", result.Detail);
        Assert.Contains("\"onChainVerified\":false", result.Detail);
        Assert.Contains("\"externalAuthorityVerified\":false", result.Detail);
        Assert.Contains("\"financialStateChanged\":false", result.Detail);
    }

    /// <summary>
    /// The reference used here is transaction-hash shaped on purpose. Shape is not proof: the
    /// payload must describe it as unverified and must never adopt anchor-claiming vocabulary,
    /// which is how a local HMAC digest previously passed for a settlement anchor in this repo.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryBlock07Trigger))]
    public async Task No_handler_names_a_field_that_claims_an_anchor(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.Contains("transaction-hash-shaped-unverified", result.Detail);
        var audited = JsonSerializer.Serialize(sink.Events);
        foreach (var banned in new[]
                 { "txHash", "tx_hash", "transactionHash", "transaction_hash", "anchorHash", "anchor_hash" })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", audited, StringComparison.OrdinalIgnoreCase);
        }
    }

    [Fact]
    public void An_anchor_claiming_block07_payload_is_refused_before_it_leaves_the_handler()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptChainEvidence.AssertMakesNoAnchorClaim(
                $$"""{"anchorHash":"{{RecordRef}}"}""", KrptBlock07SealRecordHandler.Id));

        Assert.Contains("anchorHash", error.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains(KrptBlock07SealRecordHandler.Id, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(null, Tenant, Source, true, "RECORD_REFERENCE_MISSING")]
    [InlineData(RecordRef, null, Source, true, "TENANT_MISSING")]
    [InlineData(RecordRef, Tenant, null, true, "SOURCE_SYSTEM_MISSING")]
    [InlineData(RecordRef, Tenant, Source, false, "EVIDENCE_REFERENCE_MISSING")]
    public async Task An_observation_naming_nothing_meaningful_is_refused_and_still_audited(
        string? reference, string? tenant, string? source, bool withEvidence, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptBlock07CommitRecordHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec) with
        {
            EntityId = reference,
            OrganizationId = tenant,
            SourceSystem = source,
            EvidenceReferences = withEvidence ? EvidenceRefs : [],
        });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Theory]
    [MemberData(nameof(EveryBlock07Trigger))]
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
    [MemberData(nameof(EveryBlock07Trigger))]
    public async Task A_caller_declared_authorization_downgrade_is_refused(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { Authorization = KrptAuthorization.None });

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryBlock07Trigger))]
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
    /// The catalog declares COMMIT_RECORD and SEAL_RECORD as CONTROLLED_EXECUTION. That is the
    /// register's declared mode, not permission for this handler to execute: anything other than
    /// Validate is refused as unauthorized here.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryBlock07Trigger))]
    public async Task No_execution_mode_beyond_validate_is_accepted(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        foreach (var mode in new[]
                 {
                     KrptExecutionMode.ControlledExecution, KrptExecutionMode.LiveExecution,
                     KrptExecutionMode.ApprovalRequired, KrptExecutionMode.Propose,
                 })
        {
            var result = await Handler(triggerId, registry, sink).HandleAsync(
                Envelope(registry.Get(triggerId)) with { ExecutionMode = mode });

            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        }

        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptBlock07VerifyRecordHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Block07 audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_block07_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("BLOCK07"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var ungated = registry.InDomain("BLOCK07").Where(s => !s.IsGated).ToArray();
        Assert.NotEmpty(ungated);
        foreach (var spec in ungated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }

    /// <summary>
    /// Every legal-authority BLOCK07 trigger must still be gated at the dispatcher without a
    /// grant, so recording an observation never becomes a path around the approval control.
    /// </summary>
    [Fact]
    public async Task Gated_block07_triggers_are_not_executed_without_a_grant()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("BLOCK07"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var gated = registry.InDomain("BLOCK07").Where(s => s.IsGated).ToArray();
        Assert.NotEmpty(gated);
        foreach (var spec in gated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.False(result.Executed, spec.Id);
        }
    }
}
