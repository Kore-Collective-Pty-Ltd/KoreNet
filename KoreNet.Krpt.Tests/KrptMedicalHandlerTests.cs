using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptMedicalHandlerTests
{
    private const string Tenant = "5b8e1d4a-77c3-4f02-9ae6-3c1f0b62d845";
    private const string Source = "korenet-medical-scheme-1";
    private const string Subject = "medical-member-3d91f7c4";
    private const string KoreId = "koreid-medical-8e20a5b1";

    private sealed class Sink : IKrptMedicalAuditSink
    {
        public List<KrptMedicalAudit> Events { get; } = [];
        public Func<KrptMedicalAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptMedicalAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryMedicalTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("MEDICAL"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    /// <summary>RECONCILIATION accepts its own read-only mode; the rest accept VALIDATE.</summary>
    private static KrptExecutionMode AcceptedMode(string triggerId) =>
        triggerId == KrptMedicalReconciliationHandler.Id
            ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate;

    private static KrptMedicalHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptMedicalHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptMedicalHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        KoreId = KoreId,
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-medical-0001",
        CausationId = "cause-medical-0001",
        IdempotencyKey = "idem-medical-0001",
        ExecutionMode = AcceptedMode(spec.Id),
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "claim-ref-51"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_medical_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("MEDICAL").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptMedicalHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(6, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryMedicalTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_adjudication_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("MEDICAL_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "identityVerifiedByHandler", "coverageConfirmedByHandler",
            "authorizationGrantedByHandler", "claimAdjudicatedByHandler", "paymentExecutedByHandler",
            "reconciliationPerformedByHandler", "clinicalDetailRecordedByHandler",
            "makerCheckerVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// SENSITIVE_HEALTH is the strictest classification in the catalog. KrptPii.IsPiiClassified
    /// used to test for the literal "PII", which left this domain - the data that needs it most -
    /// outside the shared detector; the family-local guard was the only thing protecting a patient
    /// identifier. The shared helper now covers SENSITIVE_HEALTH and CONFIDENTIAL too, so both
    /// guards engage here and this test pins that, rather than the gap it originally recorded.
    /// </summary>
    [Fact]
    public void Both_the_shared_detector_and_the_family_guard_protect_the_patient_reference()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptMedicalClaimHandler.Id, out var spec));
        var envelope = Envelope(spec);

        Assert.Equal("SENSITIVE_HEALTH", spec.DataClassification);
        Assert.True(KrptPii.IsPiiClassified(envelope));

        var leak = "{\"member\":\"" + Subject + "\"}";
        Assert.Throws<InvalidOperationException>(() =>
            KrptPii.AssertNoRawSubject(leak, envelope));
        Assert.Throws<InvalidOperationException>(() =>
            KrptMedicalHandlerBase.AssertNoRawSubject(leak, envelope));
    }

    [Theory]
    [MemberData(nameof(EveryMedicalTrigger))]
    public async Task The_patient_reference_is_pseudonymised(string triggerId)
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
        var published = JsonSerializer.Serialize(sink.Events.Single());
        Assert.DoesNotContain(Subject, published, StringComparison.Ordinal);
        Assert.DoesNotContain(KoreId, published, StringComparison.Ordinal);
    }

    /// <summary>In a health record the sovereign identity is the link that turns an event into a
    /// disclosure, so KoreId is guarded alongside the member reference.</summary>
    [Fact]
    public void A_payload_carrying_the_raw_koreid_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptMedicalIdentityHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptMedicalHandlerBase.AssertNoRawSubject(
                "{\"koreId\":\"" + KoreId + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryMedicalTrigger))]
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

    /// <summary>PAYMENT is the step where a provider is paid. It must refuse the mode it declares,
    /// or the handler would be the payment rather than a record of one.</summary>
    [Fact]
    public async Task Payment_refuses_controlled_execution_and_is_critical_under_maker_checker()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptMedicalPaymentHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.ControlledExecution, spec.Mode);
        Assert.Equal(KrptRisk.Critical, spec.Risk);
        Assert.Equal(KrptAuthorization.MakerChecker, spec.Authorization);
        var sink = new Sink();

        var result = await Handler(KrptMedicalPaymentHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>Guards the domain's posture: every trigger is REGULATED over SENSITIVE_HEALTH, and
    /// a catalog edit must not quietly relax either - the second one decides which guard protects
    /// the patient.</summary>
    [Fact]
    public void The_whole_domain_is_regulated_over_sensitive_health_data()
    {
        foreach (var spec in Registry().InDomain("MEDICAL"))
        {
            Assert.Equal("REGULATED", spec.AuditClassification);
            Assert.Equal("SENSITIVE_HEALTH", spec.DataClassification);
        }
    }

    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Subject, "", Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptMedicalAuthorizationHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptMedicalAuthorizationHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>The rule specific to this domain: these events prove a workflow ran, so carrying
    /// clinical content would make the audit trail itself a medical record.</summary>
    [Theory]
    [InlineData("{\"diagnosis\":\"redacted\"}")]
    [InlineData("{\"procedureCode\":\"redacted\"}")]
    [InlineData("{\"medication\":\"redacted\"}")]
    [InlineData("{\"labResult\":\"redacted\"}")]
    [InlineData("{\"nested\":{\"condition\":\"redacted\"}}")]
    public void A_payload_carrying_clinical_detail_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptMedicalHandlerBase.AssertRecordsNoClinicalDetail(payload, KrptMedicalClaimHandler.Id));

        Assert.Contains("which is clinical detail", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"approved\":true}")]
    [InlineData("{\"covered\":true}")]
    [InlineData("{\"adjudicated\":true}")]
    [InlineData("{\"nested\":{\"reimbursed\":false}}")]
    public void A_payload_asserting_an_adjudication_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptMedicalHandlerBase.AssertRecordsNoClinicalDetail(payload, KrptMedicalClaimHandler.Id));

        Assert.Contains("asserts an adjudication outcome", error.Message, StringComparison.Ordinal);
    }

    /// <summary>
    /// No figure survives, but the two guards give different reasons. A field the domain names
    /// (claimAmount, copay) is refused for asserting a figure the handler never measured; anything
    /// else is refused by the numeric guard itself, which is what makes the cover absolute.
    /// </summary>
    [Theory]
    [InlineData("{\"claimAmount\":4200}")]
    [InlineData("{\"copay\":1}")]
    [InlineData("{\"somethingHarmless\":7}")]
    public void No_numeric_value_survives_however_the_field_is_named(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptMedicalHandlerBase.AssertRecordsNoClinicalDetail(payload, KrptMedicalPaymentHandler.Id));
    }

    [Fact]
    public void An_unnamed_number_is_refused_by_the_numeric_guard_itself()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptMedicalHandlerBase.AssertRecordsNoClinicalDetail(
                "{\"somethingHarmless\":7}", KrptMedicalPaymentHandler.Id));

        Assert.Contains("a figure is itself disclosing", error.Message, StringComparison.Ordinal);
    }

    /// <summary>The emitted detail must survive the family's own guards - a "we did not do this"
    /// flag that collided with a blocklist would make every dispatch throw.</summary>
    [Fact]
    public async Task The_emitted_detail_passes_the_guards_it_is_published_through()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptMedicalCoverageHandler.Id, out var spec));

        var result = await Handler(KrptMedicalCoverageHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        KrptMedicalHandlerBase.AssertRecordsNoClinicalDetail(result.Detail, KrptMedicalCoverageHandler.Id);
        KrptMedicalHandlerBase.AssertNoRawSubject(result.Detail, Envelope(spec));
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptMedicalClaimHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptMedicalClaimHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptMedicalClaimHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptMedicalClaimHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>AUTHORIZATION and CLAIM are adjacent steps sharing a risk and an authorization; an
    /// envelope for one must never be handled by the other.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_step_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptMedicalAuthorizationHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptMedicalAuthorizationHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptMedicalClaimHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
