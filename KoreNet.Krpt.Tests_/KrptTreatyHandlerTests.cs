using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptTreatyHandlerTests
{
    private const string Tenant = "c48f1e05-7ab9-4d36-8f21-59e07b3ca6d4";
    private const string Source = "korenet-legal-registry-core-0";
    private const string SubjectRef = "treaty-instrument-za-9b23fe614d";

    private sealed class Sink : IKrptTreatyAuditSink
    {
        public List<KrptTreatyAudit> Events { get; } = [];
        public Func<KrptTreatyAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptTreatyAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryTreatyTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("TREATY"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptTreatyHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptTreatyHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptTreatyHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-treaty-0001",
        CausationId = "cause-treaty-0001",
        IdempotencyKey = "idem-treaty-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = SubjectRef,
        ExternalSystemReferences = [SubjectRef, "instrument-batch-2"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_treaty_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("TREATY").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptTreatyHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryTreatyTrigger))]
    public async Task A_sourced_treaty_event_is_recorded_and_nothing_is_ratified(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("TREATY_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "draftedByHandler", "reviewedByHandler", "approvalGrantedByHandler",
            "signedByHandler", "ratifiedByHandler", "broughtIntoForceByHandler", "suspendedByHandler",
            "terminatedByHandler", "legalAuthorityVerified", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryTreatyTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(m => m != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// TREATY is the first domain where not one trigger declares VALIDATE, so every single one
    /// refuses the mode it declares - DRAFT is PROPOSE and the other seven are APPROVAL_REQUIRED.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryTreatyTrigger))]
    public async Task Every_trigger_refuses_its_own_declared_mode(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.NotEqual(KrptExecutionMode.Validate, spec.Mode);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode });

        Assert.False(result.Executed, $"{triggerId} performed its declared {spec.Mode}");
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// The catalog marks this domain as requiring an outside authority, which is the whole reason
    /// the handler may not answer any of these triggers in their declared mode.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryTreatyTrigger))]
    public void Every_treaty_trigger_is_gated_and_requires_an_external_authority(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));

        Assert.True(spec.RequiresExternalAuthority, triggerId);
        Assert.True(spec.IsGated, triggerId);
        Assert.Equal("IMMUTABLE_EVIDENCE", spec.AuditClassification);
    }

    [Theory]
    [InlineData("", Tenant, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(SubjectRef, "", "TENANT_MISSING")]
    public async Task Unattributable_treaty_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTreatySignHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptTreatySignHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task A_treaty_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTreatyRatifyHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptTreatyRatifyHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryTreatyTrigger))]
    public async Task The_raw_subject_identifier_never_reaches_an_audit_or_a_result(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.DoesNotContain(SubjectRef, result.Detail!, StringComparison.Ordinal);
        Assert.DoesNotContain(SubjectRef, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(SubjectRef), result.Detail!, StringComparison.Ordinal);
    }

    /// <summary>
    /// KoreNet has no legal authority, and an IMMUTABLE_EVIDENCE record is the worst place for a
    /// legal claim nobody made, so these are refused outright rather than pseudonymised.
    /// </summary>
    [Theory]
    [InlineData("{\"governingLaw\":\"reported\"}", "governingLaw")]
    [InlineData("{\"signatureValid\":\"reported\"}", "signatureValid")]
    [InlineData("{\"enforceable\":\"reported\"}", "enforceable")]
    [InlineData("{\"effectiveDate\":\"reported\"}", "effectiveDate")]
    [InlineData("{\"jurisdiction\":\"reported\"}", "jurisdiction")]
    public void A_payload_asserting_a_legal_fact_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptTreatyHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptTreatyRatifyHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
        Assert.Contains("legal fact", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"version\":\"reported\"}", "version")]
    [InlineData("{\"partyCount\":\"reported\"}", "partyCount")]
    public void A_payload_naming_an_uncomputed_registry_figure_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptTreatyHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptTreatyDraftHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    /// <summary>An effective date expressed as a number is still a claim about when an instrument binds.</summary>
    [Theory]
    [InlineData("{\"value\":20260918}")]
    [InlineData("{\"nested\":{\"value\":3}}")]
    [InlineData("[{\"value\":1}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptTreatyHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptTreatyEffectiveHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_subject_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTreatyApprovalHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptTreatyHandlerBase.AssertNoRawSubject($"{{\"party\":\"{SubjectRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTreatyTerminateHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptTreatyTerminateHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptTreatySuspendHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTreatySignHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptTreatySignHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
