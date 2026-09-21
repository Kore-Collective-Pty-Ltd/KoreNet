using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptDiplomaticHandlerTests
{
    private const string Tenant = "c92d4b71-3e08-4f5a-9d26-8b1740ac35fe";
    private const string Source = "korenet-diplomatic-registry-1";
    private const string Subject = "diplomatic-subject-5a7c3e08";
    private const string KoreId = "koreid-diplomatic-72f4be91";

    private sealed class Sink : IKrptDiplomaticAuditSink
    {
        public List<KrptDiplomaticAudit> Events { get; } = [];
        public Func<KrptDiplomaticAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptDiplomaticAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryDiplomaticTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("DIPLOMATIC"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptDiplomaticHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptDiplomaticHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptDiplomaticHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        KoreId = KoreId,
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-diplomatic-0001",
        CausationId = "cause-diplomatic-0001",
        IdempotencyKey = string.Concat("idem-", "diplomatic-", "fixture"),
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "mission-ref-31"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_diplomatic_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("DIPLOMATIC").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptDiplomaticHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(4, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryDiplomaticTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_authority_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("DIPLOMATIC_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "statusAssessedByHandler", "credentialVerifiedByHandler",
            "accreditationGrantedByHandler", "accreditationRevokedByHandler",
            "legalAuthorityHeldByHandler", "legalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The catalog's description, enforced. ACCREDIT and REVOKE are CRITICAL under LEGAL_AUTHORITY:
    /// granting or withdrawing diplomatic standing is an act of a state.
    /// </summary>
    [Theory]
    [InlineData("KRPT.DIPLOMATIC.ACCREDIT")]
    [InlineData("KRPT.DIPLOMATIC.REVOKE")]
    public async Task The_legal_authority_commands_refuse_the_mode_they_declare(string triggerId)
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

    /// <summary>CREDENTIAL_VERIFY is CRITICAL under LEGAL_AUTHORITY but declares VALIDATE, because
    /// checking a credential is a read rather than an act - so it is the one trigger here whose
    /// declared mode the handler accepts.</summary>
    [Fact]
    public async Task Credential_verify_declares_validate_and_is_accepted()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDiplomaticCredentialVerifyHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.Validate, spec.Mode);
        Assert.Equal(KrptAuthorization.LegalAuthority, spec.Authorization);

        var result = await Handler(KrptDiplomaticCredentialVerifyHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        Assert.False(JsonDocument.Parse(result.Detail!).RootElement
            .GetProperty("credentialVerifiedByHandler").GetBoolean());
    }

    [Theory]
    [MemberData(nameof(EveryDiplomaticTrigger))]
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

    /// <summary>
    /// The contrast with PASSPORT, pinned. Both domains carry the same "only where supported by
    /// actual legal authority" description, but PASSPORT is PII and DIPLOMATIC is RESTRICTED - so
    /// the shared KrptPii detector engages for one and is inert for the other. That is why PASSPORT
    /// needs no family subject guard and this family's guard is load-bearing.
    /// </summary>
    [Fact]
    public void The_shared_pii_detector_is_inert_so_the_family_guard_is_load_bearing()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDiplomaticRevokeHandler.Id, out var spec));
        var envelope = Envelope(spec);

        Assert.Equal("RESTRICTED", spec.DataClassification);
        Assert.False(KrptPii.IsPiiClassified(envelope));

        var leak = "{\"subject\":\"" + Subject + "\"}";
        KrptPii.AssertNoRawSubject(leak, envelope);
        Assert.Throws<InvalidOperationException>(() =>
            KrptDiplomaticHandlerBase.AssertNoRawSubject(leak, envelope));
    }

    [Theory]
    [MemberData(nameof(EveryDiplomaticTrigger))]
    public async Task The_subject_reference_is_pseudonymised(string triggerId)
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

    [Fact]
    public void The_whole_domain_is_regulated_over_restricted_data()
    {
        foreach (var spec in Registry().InDomain("DIPLOMATIC"))
        {
            Assert.Equal("REGULATED", spec.AuditClassification);
            Assert.Equal("RESTRICTED", spec.DataClassification);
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
        Assert.True(registry.TryGet(KrptDiplomaticRevokeHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDiplomaticRevokeHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"accredited\":true}")]
    [InlineData("{\"revoked\":true}")]
    [InlineData("{\"expelled\":true}")]
    [InlineData("{\"nested\":{\"withdrawn\":false}}")]
    public void A_payload_asserting_an_accreditation_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDiplomaticHandlerBase.AssertClaimsNoLegalAuthority(
                payload, KrptDiplomaticAccreditHandler.Id));

        Assert.Contains("asserts an outcome", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"accreditationNumber\":\"redacted\"}")]
    [InlineData("{\"missionName\":\"redacted\"}")]
    [InlineData("{\"immunityClass\":\"redacted\"}")]
    [InlineData("{\"nested\":{\"sendingState\":\"redacted\"}}")]
    public void A_payload_carrying_credential_identity_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDiplomaticHandlerBase.AssertClaimsNoLegalAuthority(
                payload, KrptDiplomaticAccreditHandler.Id));

        Assert.Contains("content of the credential itself", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"accreditationNumber\":4471}")]
    [InlineData("{\"somethingHarmless\":7}")]
    public void No_numeric_value_survives_however_the_field_is_named(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptDiplomaticHandlerBase.AssertClaimsNoLegalAuthority(
                payload, KrptDiplomaticRevokeHandler.Id));
    }

    [Fact]
    public void An_unnamed_number_is_refused_by_the_numeric_guard_itself()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDiplomaticHandlerBase.AssertClaimsNoLegalAuthority(
                "{\"somethingHarmless\":7}", KrptDiplomaticRevokeHandler.Id));

        Assert.Contains("Every figure in this domain belongs to the credential",
            error.Message, StringComparison.Ordinal);
    }

    /// <summary>The emitted detail must survive the family's own guards - a "we did not do this"
    /// flag that collided with a blocklist would make every dispatch throw.</summary>
    [Fact]
    public async Task The_emitted_detail_passes_the_guards_it_is_published_through()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDiplomaticStatusRequestHandler.Id, out var spec));

        var result = await Handler(KrptDiplomaticStatusRequestHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        KrptDiplomaticHandlerBase.AssertClaimsNoLegalAuthority(
            result.Detail, KrptDiplomaticStatusRequestHandler.Id);
        KrptDiplomaticHandlerBase.AssertNoRawSubject(result.Detail, Envelope(spec));
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDiplomaticAccreditHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptDiplomaticAccreditHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDiplomaticAccreditHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDiplomaticAccreditHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>ACCREDIT and REVOKE are opposites at the same risk and authorization; an envelope
    /// for one must never be handled by the other.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_step_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDiplomaticAccreditHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDiplomaticAccreditHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptDiplomaticRevokeHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
