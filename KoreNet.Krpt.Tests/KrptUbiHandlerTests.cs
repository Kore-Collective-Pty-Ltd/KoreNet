using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptUbiHandlerTests
{
    private const string Tenant = "7f0a52c1-9d34-4ab8-8e15-40c93b7d6ef2";
    private const string Source = "korenet-ubi-registry-1";
    private const string Subject = "ubi-recipient-b83e5f10";
    private const string KoreId = "koreid-ubi-1d7a49c6";

    private sealed class Sink : IKrptUbiAuditSink
    {
        public List<KrptUbiAudit> Events { get; } = [];
        public Func<KrptUbiAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptUbiAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryUbiTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("UBI"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    /// <summary>PAYMENT_RECONCILE accepts its own read-only mode; the rest accept VALIDATE.</summary>
    private static KrptExecutionMode AcceptedMode(string triggerId) =>
        triggerId == KrptUbiPaymentReconcileHandler.Id
            ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate;

    private static KrptUbiHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptUbiHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptUbiHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        KoreId = KoreId,
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-ubi-0001",
        CausationId = "cause-ubi-0001",
        IdempotencyKey = "idem-ubi-0001",
        ExecutionMode = AcceptedMode(spec.Id),
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "enrolment-ref-19"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_ubi_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("UBI").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptUbiHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(6, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryUbiTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_payment_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("UBI_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "eligibilityDeterminedByHandler", "enrollmentApprovedByHandler",
            "paymentExecutedByHandler", "reconciliationPerformedByHandler",
            "paymentsSuspendedByHandler", "paymentsRestoredByHandler", "makerCheckerVerified",
            "operatorAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The domain's asymmetry, pinned. SUSPEND is the only UBI trigger authorized OPERATOR - one
    /// person can stop a recipient's basic income - while RESTORE requires MAKER_CHECKER to start
    /// it again. A catalog edit that levelled the two would change who can strand someone, so the
    /// difference is asserted rather than assumed.
    /// </summary>
    [Fact]
    public void Suspending_income_needs_one_operator_but_restoring_it_needs_two()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUbiSuspendHandler.Id, out var suspend));
        Assert.True(registry.TryGet(KrptUbiRestoreHandler.Id, out var restore));

        Assert.Equal(KrptAuthorization.Operator, suspend.Authorization);
        Assert.Equal(KrptAuthorization.MakerChecker, restore.Authorization);
        Assert.Equal(suspend.Risk, restore.Risk);
        Assert.Equal(suspend.Kind, restore.Kind);

        var operatorAuthorized = Registry().InDomain("UBI")
            .Where(spec => spec.Authorization == KrptAuthorization.Operator)
            .Select(spec => spec.Id).ToArray();
        Assert.Equal(KrptUbiSuspendHandler.Id, Assert.Single(operatorAuthorized));
    }

    [Theory]
    [MemberData(nameof(EveryUbiTrigger))]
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

    /// <summary>PAYMENT is the step where money reaches a recipient. It must refuse the mode it
    /// declares, or the handler would be the payment rather than a record of one.</summary>
    [Fact]
    public async Task Payment_refuses_controlled_execution_and_is_critical_under_maker_checker()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUbiPaymentHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.ControlledExecution, spec.Mode);
        Assert.Equal(KrptRisk.Critical, spec.Risk);
        Assert.Equal(KrptAuthorization.MakerChecker, spec.Authorization);
        var sink = new Sink();

        var result = await Handler(KrptUbiPaymentHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryUbiTrigger))]
    public async Task The_recipient_reference_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Subject, result.Detail!, StringComparison.Ordinal);
        Assert.DoesNotContain(KoreId, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Subject),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("subjectReference").GetString());
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(sink.Events.Single()),
            StringComparison.Ordinal);
    }

    /// <summary>
    /// UBI is PII, so the shared KrptPii detector engages and covers every subject field the
    /// envelope carries. That is why this family defines no subject guard of its own - a local copy
    /// would duplicate the shared detector exactly.
    /// </summary>
    [Theory]
    [InlineData(Subject)]
    [InlineData(KoreId)]
    public void The_shared_pii_detector_covers_the_subject_fields(string rawValue)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUbiSuspendHandler.Id, out var spec));
        var envelope = Envelope(spec);

        Assert.Equal("PII", spec.DataClassification);
        Assert.True(KrptPii.IsPiiClassified(envelope));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptPii.AssertNoRawSubject("{\"leaked\":\"" + rawValue + "\"}", envelope));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void The_whole_domain_is_regulated_over_pii()
    {
        foreach (var spec in Registry().InDomain("UBI"))
        {
            Assert.Equal("REGULATED", spec.AuditClassification);
            Assert.Equal("PII", spec.DataClassification);
        }
    }

    /// <summary>An unsourced SUSPEND is the entry that matters most: one operator produces it, two
    /// are needed to undo it, so it is refused rather than recorded with a gap.</summary>
    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Subject, "", Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_suspensions_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUbiSuspendHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptUbiSuspendHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"paid\":true}")]
    [InlineData("{\"suspended\":true}")]
    [InlineData("{\"restored\":true}")]
    [InlineData("{\"withheld\":true}")]
    [InlineData("{\"nested\":{\"disbursed\":false}}")]
    public void A_payload_asserting_a_disbursement_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptUbiHandlerBase.AssertPaysNothing(payload, KrptUbiSuspendHandler.Id));

        Assert.Contains("asserts an outcome", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"paymentAmount\":1200}")]
    [InlineData("{\"stipend\":1}")]
    [InlineData("{\"somethingHarmless\":7}")]
    public void No_numeric_value_survives_however_the_field_is_named(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptUbiHandlerBase.AssertPaysNothing(payload, KrptUbiPaymentHandler.Id));
    }

    [Fact]
    public void An_unnamed_number_is_refused_by_the_numeric_guard_itself()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptUbiHandlerBase.AssertPaysNothing("{\"somethingHarmless\":7}", KrptUbiPaymentHandler.Id));

        Assert.Contains("a figure is the recipient's income", error.Message, StringComparison.Ordinal);
    }

    /// <summary>The emitted detail must survive the family's own guards - a "we did not do this"
    /// flag that collided with a blocklist would make every dispatch throw.</summary>
    [Fact]
    public async Task The_emitted_detail_passes_the_guards_it_is_published_through()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUbiEnrollmentHandler.Id, out var spec));

        var result = await Handler(KrptUbiEnrollmentHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        KrptUbiHandlerBase.AssertPaysNothing(result.Detail, KrptUbiEnrollmentHandler.Id);
        KrptPii.AssertNoRawSubject(result.Detail, Envelope(spec));
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUbiPaymentHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptUbiPaymentHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUbiEnrollmentHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptUbiEnrollmentHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>SUSPEND and RESTORE are opposites at the same risk and kind; an envelope for one
    /// must never be handled by the other. They also differ in authorization, so the metadata check
    /// catches it first - both refusals matter.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_step_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUbiSuspendHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptUbiSuspendHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptUbiRestoreHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
