using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptLedgerHydrationHandlerTests
{
    private const string Tenant = "c71f2a94-8d05-4f63-9a2b-6e10d4c8f7a1";
    private const string Source = "legacy-core-banking-export-2019";
    private const string Subject = "hydration-batch-2019-Q4-0007";

    private sealed class Sink : IKrptLedgerHydrationAuditSink
    {
        public List<KrptLedgerHydrationAudit> Events { get; } = [];
        public Func<KrptLedgerHydrationAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptLedgerHydrationAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryLedgerHydrationTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("LEDGER_HYDRATION"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptLedgerHydrationHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptLedgerHydrationHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptLedgerHydrationHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-hydration-0001",
        CausationId = "cause-hydration-0001",
        IdempotencyKey = "idem-hydration-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_ledger_hydration_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("LEDGER_HYDRATION").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptLedgerHydrationHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryLedgerHydrationTrigger))]
    public async Task A_well_formed_hydration_observation_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("HYDRATION_OBSERVATION_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(Source, audit.SourceSystem);
        Assert.Equal(KrptLedgerHydrationEvidence.UnverifiedClaim, audit.VerificationStatus);
    }

    /// <summary>
    /// The whole point of this domain is importing somebody else's history. The catalog says the
    /// import "is never independently-verified settlement until evidence exists" - so a handler
    /// that reads no source ledger and writes no destination ledger must never report that it
    /// hydrated, reconciled or settled anything.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryLedgerHydrationTrigger))]
    public async Task No_handler_claims_the_ledger_was_mutated_or_the_import_verified(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.Contains("\"ledgerMutatedByHandler\":false", result.Detail);
        Assert.Contains("\"financialStateChanged\":false", result.Detail);
        Assert.Contains("\"externalAuthorityVerified\":false", result.Detail);
        Assert.Contains("\"importedRecordsVerifiedByHandler\":false", result.Detail);
        Assert.Contains($"\"verificationStatus\":\"{KrptLedgerHydrationEvidence.UnverifiedClaim}\"", result.Detail);
        var published = JsonSerializer.Serialize(sink.Events);
        foreach (var banned in new[]
                 {
                     "reconciledBalance", "verifiedBalance", "confirmedBalance",
                     "settledAmount", "settledBalance", "authoritativeBalance",
                 })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", published, StringComparison.OrdinalIgnoreCase);
        }
    }

    [Fact]
    public void A_settled_state_claiming_field_name_is_refused()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptLedgerHydrationEvidence.AssertMakesNoSettledStateClaim(
                """{"reconciledBalance":"1000000.00"}""", KrptLedgerHydrationImportHandler.Id));

        Assert.Contains("reconciledbalance", error.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("hydrationSubject", error.Message, StringComparison.Ordinal);
        Assert.Contains(KrptLedgerHydrationImportHandler.Id, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData(null, Tenant, Source, "HYDRATION_SUBJECT_MISSING")]
    [InlineData(Subject, null, Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_import_is_refused_and_still_audited(
        string? subject, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptLedgerHydrationImportHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = subject, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryLedgerHydrationTrigger))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { DataClassification = "PUBLIC" });

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryLedgerHydrationTrigger))]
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
    /// COMMIT is the trigger the catalog declares CONTROLLED_EXECUTION under HUMAN_APPROVAL.
    /// Asking this handler for that mode must refuse rather than quietly record an observation,
    /// because nothing here performs the commit the mode names.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Reconcile)]
    public async Task An_actuating_mode_is_refused_as_unauthorized(KrptExecutionMode mode)
    {
        var registry = Registry();
        var spec = registry.Get(KrptLedgerHydrationCommitHandler.Id);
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
        var spec = registry.Get(KrptLedgerHydrationCompleteHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Ledger hydration audit delivery unconfirmed.", error.Message);
    }

    /// <summary>
    /// Every trigger must resolve through the dispatcher to a real outcome. Ungated ones run;
    /// gated ones refuse for want of approval - never NotImplemented, which would mean the
    /// handler was never wired and the catalog is claiming capability that does not exist.
    /// </summary>
    [Fact]
    public async Task Ledger_hydration_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        var specs = registry.InDomain("LEDGER_HYDRATION").ToArray();
        foreach (var spec in specs)
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        Assert.NotEmpty(specs);
        foreach (var spec in specs)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
            if (spec.IsGated)
            {
                Assert.False(result.Executed, spec.Id);
                Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
            }
            else
            {
                Assert.True(result.Executed, spec.Id);
            }
        }
    }
}
