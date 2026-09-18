using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptDqsHandlerTests
{
    private const string Tenant = "3a8d51e7-4c26-49bf-b03e-71ca6d92f845";
    private const string Source = "korenet-dqs-pipeline-6";
    private const string Subject = "dqs-dataset-batch-2e64b1c9";

    private sealed class Sink : IKrptDqsAuditSink
    {
        public List<KrptDqsAudit> Events { get; } = [];
        public Func<KrptDqsAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptDqsAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryDqsTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("DQS"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    /// <summary>RECONCILE accepts its own read-only mode; the rest accept VALIDATE.</summary>
    private static KrptExecutionMode AcceptedMode(string triggerId) =>
        triggerId == KrptDqsDataReconcileHandler.Id
            ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate;

    private static KrptDqsHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptDqsHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptDqsHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-dqs-0001",
        CausationId = "cause-dqs-0001",
        IdempotencyKey = "idem-dqs-0001",
        ExecutionMode = AcceptedMode(spec.Id),
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "source-feed-31"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_dqs_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("DQS").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptDqsHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(7, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryDqsTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_processing_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("DATA_QUALITY_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "dataIngestedByHandler", "validationPerformedByHandler",
            "duplicatesRemovedByHandler", "reconciliationPerformedByHandler",
            "correctionAppliedByHandler", "dataSealedByHandler", "makerCheckerVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryDqsTrigger))]
    public async Task The_dataset_subject_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Subject, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Subject),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("subjectReference").GetString());
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryDqsTrigger))]
    public async Task Only_the_one_accepted_read_only_mode_is_allowed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(mode => mode != AcceptedMode(triggerId)))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode })
                .WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// RECONCILE accepts the mode it declares because reconciling is a read-only comparison -
    /// refusing it would make the trigger unreachable. CORRECT does the opposite: it declares
    /// APPROVAL_REQUIRED under MAKER_CHECKER and refuses it, because a handler that ran on that
    /// mode would be the correction rather than a record of one.
    /// </summary>
    [Fact]
    public async Task Reconcile_accepts_its_declared_mode_but_correct_refuses_its_own()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDqsDataReconcileHandler.Id, out var reconcile));
        Assert.True(registry.TryGet(KrptDqsDataCorrectHandler.Id, out var correct));
        Assert.Equal(KrptExecutionMode.Reconcile, reconcile.Mode);
        Assert.Equal(KrptExecutionMode.ApprovalRequired, correct.Mode);
        Assert.Equal(KrptAuthorization.MakerChecker, correct.Authorization);

        var reconciled = await Handler(KrptDqsDataReconcileHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(reconcile) with { ExecutionMode = reconcile.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.True(reconciled.Executed);

        var corrected = await Handler(KrptDqsDataCorrectHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(correct) with { ExecutionMode = correct.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.False(corrected.Executed);
        Assert.Equal("UNSUPPORTED_MODE", corrected.Detail);
    }

    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Subject, "", Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDqsDataSealHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDqsDataSealHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"sealed\":true}")]
    [InlineData("{\"corrected\":true}")]
    [InlineData("{\"deduplicated\":false}")]
    [InlineData("{\"reconciled\":true}")]
    [InlineData("{\"immutable\":true}")]
    [InlineData("{\"nested\":{\"qualityPassed\":false}}")]
    public void A_payload_asserting_processing_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDqsHandlerBase.AssertProcessesNothing(payload, KrptDqsDataSealHandler.Id));

        Assert.Contains("asserts processing", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"rowCount\":4200}")]
    [InlineData("{\"duplicateCount\":7}")]
    [InlineData("{\"qualityScore\":98}")]
    public void A_payload_reporting_an_unmeasured_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptDqsHandlerBase.AssertProcessesNothing(payload, KrptDqsDataValidateHandler.Id));
    }

    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDqsHandlerBase.AssertProcessesNothing(
                "{\"somethingHarmless\":7}", KrptDqsDataIngestHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_subject_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDqsDataDeduplicateHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDqsHandlerBase.AssertNoRawSubject(
                "{\"batch\":\"" + Subject + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDqsDataQualityAlertHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptDqsDataQualityAlertHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDqsDataQualityAlertHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDqsDataQualityAlertHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_envelope_addressed_to_another_stage_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDqsDataValidateHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDqsDataValidateHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptDqsDataSealHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>Every id in this domain has three segments; none may lose one to the prefix
    /// arithmetic that builds the event name.</summary>
    [Theory]
    [MemberData(nameof(EveryDqsTrigger))]
    public async Task The_event_name_keeps_every_segment_of_the_trigger_id(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.Equal(triggerId.ToLowerInvariant() + ".completed", sink.Events.Single().EventType);
    }
}
