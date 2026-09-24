using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptLedgerMergeHandlerTests
{
    private const string Tenant = "3f7c1a90-6d24-4b11-9f8e-71c0a5d2e604";
    private const string Source = "koreledger-merge-worker-0";
    private const string MergeRef = "merge-set-2026-09-14-0007";

    private sealed class Sink : IKrptLedgerMergeAuditSink
    {
        public List<KrptLedgerMergeAudit> Events { get; } = [];
        public Func<KrptLedgerMergeAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptLedgerMergeAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryLedgerMergeTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("LEDGER_MERGE"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptLedgerMergeHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptLedgerMergeHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptLedgerMergeHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-ledger-merge-0001",
        CausationId = "cause-ledger-merge-0001",
        IdempotencyKey = "idem-ledger-merge-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = MergeRef,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_ledger_merge_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("LEDGER_MERGE").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptLedgerMergeHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryLedgerMergeTrigger))]
    public async Task A_well_formed_merge_observation_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("MERGE_OBSERVATION_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        // The observation must name where it came from; that provenance is the only thing recorded.
        Assert.Equal(Source, audit.SourceSystem);
        Assert.Equal(MergeRef, audit.MergeReference);
        Assert.Contains($"\"sourceSystem\":\"{Source}\"", result.Detail);
    }

    /// <summary>
    /// The merge itself happens somewhere this process cannot see. A handler that records the
    /// report must not let that report read as an applied, reconciled or conflict-free merge -
    /// that shape is how a "reconciliation complete" claim gets made with nothing behind it.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryLedgerMergeTrigger))]
    public async Task No_handler_claims_the_ledger_was_merged_or_reconciled(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.Contains("\"ledgerMutatedByHandler\":false", result.Detail);
        Assert.Contains("\"financialStateChanged\":false", result.Detail);
        Assert.Contains("\"externalAuthorityVerified\":false", result.Detail);
        Assert.Contains("\"mergeAppliedByHandler\":false", result.Detail);
        Assert.Contains("\"conflictsResolvedByHandler\":false", result.Detail);
        Assert.Contains("\"balancesVerifiedByHandler\":false", result.Detail);
        var audited = JsonSerializer.Serialize(sink.Events);
        foreach (var banned in new[]
                 {
                     "merged", "mergeCompleted", "mergeApplied", "ledgerUpdated", "reconciled",
                     "balancesReconciled", "balancesMatch", "conflictsResolved", "sourceRecordsDeleted",
                 })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", audited, StringComparison.OrdinalIgnoreCase);
        }
    }

    [Fact]
    public void A_merge_claiming_field_name_is_refused()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptLedgerMergeEvidence.AssertMakesNoMergeClaim(
                $$"""{"balancesReconciled":true,"mergeReference":"{{MergeRef}}"}""",
                KrptLedgerMergeCommitHandler.Id));

        Assert.Contains("balancesReconciled", error.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("mergeReference", error.Message, StringComparison.Ordinal);
        Assert.Contains(KrptLedgerMergeCommitHandler.Id, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(null, Tenant, Source, "MERGE_REFERENCE_MISSING")]
    [InlineData(MergeRef, null, Source, "TENANT_MISSING")]
    [InlineData(MergeRef, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unattributable_merge_step_is_refused_and_still_audited(
        string? reference, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptLedgerMergeReconcileHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = reference, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryLedgerMergeTrigger))]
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
    [MemberData(nameof(EveryLedgerMergeTrigger))]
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
    /// COMMIT declares CONTROLLED_EXECUTION and RECONCILE declares RECONCILE in the catalog. The
    /// catalog saying a step executes does not make this handler an executor: an envelope asking
    /// for one of those modes is refused as unauthorized, not honoured.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.Propose)]
    public async Task An_actuating_mode_is_refused_as_unauthorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(KrptLedgerMergeCommitHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptLedgerMergeApproveHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Ledger merge audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_ledger_merge_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("LEDGER_MERGE"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var ungated = registry.InDomain("LEDGER_MERGE").Where(s => !s.IsGated).ToArray();
        Assert.NotEmpty(ungated);
        foreach (var spec in ungated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }
}
