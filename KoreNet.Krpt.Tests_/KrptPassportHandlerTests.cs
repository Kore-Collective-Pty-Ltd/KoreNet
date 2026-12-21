using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptPassportHandlerTests
{
    private const string Tenant = "a41c9e3d-6b28-4f70-93de-71b5c0428eaf";
    private const string Source = "korenet-passport-registry-1";
    private const string Subject = "passport-applicant-6c2f81ad";
    private const string KoreId = "koreid-passport-49b3ce07";

    private sealed class Sink : IKrptPassportAuditSink
    {
        public List<KrptPassportAudit> Events { get; } = [];
        public Func<KrptPassportAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptPassportAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryPassportTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("PASSPORT"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptPassportHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptPassportHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptPassportHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        KoreId = KoreId,
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-passport-0001",
        CausationId = "cause-passport-0001",
        IdempotencyKey = "idem-passport-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "application-ref-77"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_passport_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("PASSPORT").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptPassportHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(6, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryPassportTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_authority_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("PASSPORT_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "identityVerifiedByHandler", "applicationAssessedByHandler",
            "approvalGrantedByHandler", "documentIssuedByHandler", "documentRevokedByHandler",
            "documentRenewedByHandler", "legalAuthorityHeldByHandler", "legalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The catalog's description, enforced. ISSUE and REVOKE are COMMANDs under LEGAL_AUTHORITY -
    /// acts of a state. A handler that ran on the mode they declare would be performing the act,
    /// which is what "implemented ONLY where supported by actual legal authority" forbids.
    /// </summary>
    [Theory]
    [InlineData("KRPT.PASSPORT.ISSUE")]
    [InlineData("KRPT.PASSPORT.REVOKE")]
    [InlineData("KRPT.PASSPORT.APPROVE")]
    [InlineData("KRPT.PASSPORT.RENEW")]
    public async Task The_legal_authority_triggers_refuse_the_mode_they_declare(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.Equal(KrptExecutionMode.ApprovalRequired, spec.Mode);
        Assert.Equal(KrptAuthorization.LegalAuthority, spec.Authorization);
        Assert.Equal(KrptRisk.Critical, spec.Risk);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryPassportTrigger))]
    public async Task Only_validate_is_accepted(string triggerId)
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

    [Theory]
    [MemberData(nameof(EveryPassportTrigger))]
    public async Task The_applicant_reference_is_pseudonymised(string triggerId)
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
    /// The inverse of MEDICAL, and the reason this family defines no subject guard of its own.
    /// PASSPORT is dataClassification PII, so the shared KrptPii detector engages - and it already
    /// covers every subject field the envelope carries. A family-local copy would be pure
    /// duplication and a second place to keep in step.
    /// </summary>
    [Theory]
    [InlineData(Subject)]
    [InlineData(KoreId)]
    [InlineData("passport-actor-2e7d64bb")]
    public void The_shared_pii_detector_covers_every_subject_field(string rawValue)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPassportIssueHandler.Id, out var spec));
        var envelope = Envelope(spec) with { ActorId = "passport-actor-2e7d64bb" };

        Assert.Equal("PII", spec.DataClassification);
        Assert.True(KrptPii.IsPiiClassified(envelope));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptPii.AssertNoRawSubject("{\"leaked\":\"" + rawValue + "\"}", envelope));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    /// <summary>Guards the domain's posture: every trigger is REGULATED over PII.</summary>
    [Fact]
    public void The_whole_domain_is_regulated_over_pii()
    {
        foreach (var spec in Registry().InDomain("PASSPORT"))
        {
            Assert.Equal("REGULATED", spec.AuditClassification);
            Assert.Equal("PII", spec.DataClassification);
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
        Assert.True(registry.TryGet(KrptPassportIssueHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptPassportIssueHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"issued\":true}")]
    [InlineData("{\"revoked\":true}")]
    [InlineData("{\"granted\":true}")]
    [InlineData("{\"nested\":{\"renewed\":false}}")]
    public void A_payload_asserting_an_issuance_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptPassportHandlerBase.AssertClaimsNoLegalAuthority(payload, KrptPassportIssueHandler.Id));

        Assert.Contains("asserts an outcome", error.Message, StringComparison.Ordinal);
    }

    /// <summary>The rule that keeps "only where supported by actual legal authority" true in
    /// practice: the event stream must not become a parallel identity register.</summary>
    [Theory]
    [InlineData("{\"passportNumber\":\"redacted\"}")]
    [InlineData("{\"mrz\":\"redacted\"}")]
    [InlineData("{\"placeOfBirth\":\"redacted\"}")]
    [InlineData("{\"nationality\":\"redacted\"}")]
    [InlineData("{\"nested\":{\"dateOfBirth\":\"redacted\"}}")]
    public void A_payload_carrying_document_identity_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptPassportHandlerBase.AssertClaimsNoLegalAuthority(payload, KrptPassportIssueHandler.Id));

        Assert.Contains("content of the document itself", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"passportNumber\":123456789}")]
    [InlineData("{\"somethingHarmless\":7}")]
    public void No_numeric_value_survives_however_the_field_is_named(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptPassportHandlerBase.AssertClaimsNoLegalAuthority(payload, KrptPassportRevokeHandler.Id));
    }

    [Fact]
    public void An_unnamed_number_is_refused_by_the_numeric_guard_itself()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptPassportHandlerBase.AssertClaimsNoLegalAuthority(
                "{\"somethingHarmless\":7}", KrptPassportRevokeHandler.Id));

        Assert.Contains("Every figure in this domain belongs to the document",
            error.Message, StringComparison.Ordinal);
    }

    /// <summary>The emitted detail must survive the family's own guards - a "we did not do this"
    /// flag that collided with a blocklist would make every dispatch throw.</summary>
    [Fact]
    public async Task The_emitted_detail_passes_the_guards_it_is_published_through()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPassportApplicationHandler.Id, out var spec));

        var result = await Handler(KrptPassportApplicationHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        KrptPassportHandlerBase.AssertClaimsNoLegalAuthority(
            result.Detail, KrptPassportApplicationHandler.Id);
        KrptPii.AssertNoRawSubject(result.Detail, Envelope(spec));
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPassportRevokeHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptPassportRevokeHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPassportIssueHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptPassportIssueHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>ISSUE and REVOKE share a kind, risk and authorization and are opposites in effect;
    /// an envelope for one must never be handled by the other.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_step_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptPassportIssueHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptPassportIssueHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptPassportRevokeHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
