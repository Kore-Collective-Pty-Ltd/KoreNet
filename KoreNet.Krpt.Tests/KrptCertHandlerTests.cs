using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptCertHandlerTests
{
    private const string Tenant = "6b19d743-8e50-4a27-95cf-2074ae31d8b6";
    private const string Source = "korenet-cert-engine-2";
    private const string Subject = "cert-applicant-9f3d05ea";

    private sealed class Sink : IKrptCertAuditSink
    {
        public List<KrptCertAudit> Events { get; } = [];
        public Func<KrptCertAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptCertAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryCertTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("CERT"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptCertHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptCertHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptCertHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-cert-0001",
        CausationId = "cause-cert-0001",
        IdempotencyKey = "idem-cert-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "assessment-17"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_cert_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("CERT").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptCertHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(7, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryCertTrigger))]
    public async Task A_sourced_observation_is_recorded_and_nothing_is_certified(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("CERTIFICATION_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "certificateIssuedByHandler", "certificateApprovedByHandler",
            "certificateRejectedByHandler", "certificateRenewedByHandler", "scoreComputedByHandler",
            "humanApprovalVerified", "certificateLabelledRegulatory" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The domain's stated invariant. The record is REGULATED because of how it must be retained;
    /// the certificate it describes is internal, and saying otherwise would borrow an authority
    /// KoreNet does not hold.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryCertTrigger))]
    public async Task The_record_is_regulated_but_the_certificate_is_not_labelled_regulatory(
        string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.Equal("REGULATED", spec.AuditClassification);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(JsonDocument.Parse(result.Detail!).RootElement
            .GetProperty("certificateLabelledRegulatory").GetBoolean());
    }

    [Theory]
    [InlineData("{\"regulatory\":true}")]
    [InlineData("{\"accredited\":true}")]
    [InlineData("{\"statutory\":true}")]
    [InlineData("{\"licensed\":true}")]
    [InlineData("{\"nested\":{\"officialCertificate\":true}}")]
    public void A_payload_labelling_the_certificate_regulatory_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptCertHandlerBase.AssertCertifiesNothing(payload, KrptCertApproveHandler.Id));

        Assert.Contains("never labelled regulatory", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryCertTrigger))]
    public async Task The_subject_is_pseudonymised(string triggerId)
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
    [MemberData(nameof(EveryCertTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(mode => mode != KrptExecutionMode.Validate))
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
    /// PROPOSE is refused along with the approval modes. A proposal is a record somebody else must
    /// act on, and creating one is not this handler's to do.
    /// </summary>
    [Fact]
    public async Task Request_refuses_propose_and_approve_refuses_approval_required()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCertRequestHandler.Id, out var request));
        Assert.True(registry.TryGet(KrptCertApproveHandler.Id, out var approve));
        Assert.Equal(KrptExecutionMode.Propose, request.Mode);
        Assert.Equal(KrptExecutionMode.ApprovalRequired, approve.Mode);
        Assert.Equal(KrptAuthorization.HumanApproval, approve.Authorization);

        foreach (var (spec, sink) in new[] { (request, new Sink()), (approve, new Sink()) })
        {
            var result = await Handler(spec.Id, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
                .WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.False(result.Executed);
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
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
        Assert.True(registry.TryGet(KrptCertApproveHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptCertApproveHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"certified\":true}")]
    [InlineData("{\"approved\":true}")]
    [InlineData("{\"renewed\":false}")]
    [InlineData("{\"valid\":true}")]
    [InlineData("{\"nested\":{\"issued\":true}}")]
    public void A_payload_stating_a_certification_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptCertHandlerBase.AssertCertifiesNothing(payload, KrptCertApproveHandler.Id));

        Assert.Contains("states a certification outcome", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"score\":88}")]
    [InlineData("{\"validityDays\":365}")]
    [InlineData("{\"rating\":4}")]
    public void A_payload_reporting_an_uncomputed_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptCertHandlerBase.AssertCertifiesNothing(payload, KrptCertScoreHandler.Id));
    }

    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptCertHandlerBase.AssertCertifiesNothing(
                "{\"somethingHarmless\":7}", KrptCertValidateHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_subject_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCertRenewHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptCertHandlerBase.AssertNoRawSubject(
                "{\"applicant\":\"" + Subject + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCertExpireHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptCertExpireHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCertApproveHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptCertApproveHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>APPROVE and REJECT are the two ends of the decision; neither may handle the
    /// other's envelope.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_trigger_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCertApproveHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptCertApproveHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptCertRejectHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
