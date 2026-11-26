using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptDataGovernanceHandlerTests
{
    private const string Tenant = "5c83d1fe-72ab-4d09-9e14-6b7f2a0c85d3";
    private const string Source = "korenet-data-custodian-0";
    private const string Subject = "data-subject-record-set-9f41c7";

    /// <summary>
    /// RETENTION declares VALIDATE and is implemented in KrptRetentionHandler, where it evaluates
    /// a policy without disposing of anything. It is the only DATA trigger that accepts its
    /// declared mode, so it is not part of this family.
    /// </summary>
    private static readonly string[] HandledElsewhere = ["KRPT.DATA.RETENTION"];

    private sealed class Sink : IKrptDataGovernanceAuditSink
    {
        public List<KrptDataGovernanceAudit> Events { get; } = [];
        public Func<KrptDataGovernanceAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptDataGovernanceAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryPolicyTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("DATA")
            .Where(spec => !HandledElsewhere.Contains(spec.Id)))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptDataGovernanceHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptDataGovernanceHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptDataGovernanceHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-data-0001",
        CausationId = "cause-data-0001",
        IdempotencyKey = "idem-data-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "matter-2026-114"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_data_policy_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("DATA").Select(spec => spec.Id)
            .Where(id => !HandledElsewhere.Contains(id))
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptDataGovernanceHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    /// <summary>Guards the exclusion above: silently growing it would hide a missing handler.</summary>
    [Fact]
    public void The_data_domain_is_five_policy_triggers_plus_one_read_only_one()
    {
        var all = Registry().InDomain("DATA").Select(spec => spec.Id).ToArray();

        Assert.Equal(6, all.Length);
        Assert.All(HandledElsewhere, id => Assert.Contains(id, all));
    }

    [Theory]
    [MemberData(nameof(EveryPolicyTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_disposal_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("DATA_POLICY_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "archivePerformedByHandler", "restorePerformedByHandler",
            "legalHoldAppliedByHandler", "accessGrantedByHandler", "redactionPerformedByHandler",
            "legalAuthorityVerified", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The catalog's DATA invariant is that retention expiry never deletes IMMUTABLE_EVIDENCE.
    /// Every payload this family emits states that positively, so a consumer reading a redaction
    /// record cannot infer evidence was destroyed alongside it.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryPolicyTrigger))]
    public async Task Immutable_evidence_is_asserted_preserved_on_every_trigger(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));

        var result = await Handler(triggerId, registry, new Sink())
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(JsonDocument.Parse(result.Detail!).RootElement
            .GetProperty("immutableEvidencePreserved").GetBoolean());
    }

    [Theory]
    [MemberData(nameof(EveryPolicyTrigger))]
    public async Task The_data_subject_identifier_is_pseudonymised(string triggerId)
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
    [MemberData(nameof(EveryPolicyTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(mode => mode != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode }).WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// Accepting the declared mode would be the actuation this layer does not perform: a handler
    /// that ran on APPROVAL_REQUIRED would be asserting the redaction took place.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryPolicyTrigger))]
    public async Task Each_trigger_refuses_the_mode_it_declares(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.NotEqual(KrptExecutionMode.Validate, spec.Mode);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed, $"{triggerId} accepted its declared {spec.Mode}");
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>Guards the test above: if the catalog changed, it would silently go vacuous.</summary>
    [Fact]
    public void One_policy_trigger_is_controlled_execution_and_four_are_approval_required()
    {
        var byMode = Registry().InDomain("DATA")
            .Where(spec => !HandledElsewhere.Contains(spec.Id)).ToLookup(spec => spec.Mode);

        Assert.Single(byMode[KrptExecutionMode.ControlledExecution]);
        Assert.Equal(4, byMode[KrptExecutionMode.ApprovalRequired].Count());
    }

    /// <summary>
    /// LEGAL_HOLD and REDACTION are the two CRITICAL triggers, and both sit under LEGAL_AUTHORITY.
    /// Pinning that here means a catalog edit downgrading either one fails a test rather than
    /// quietly widening who can order a redaction.
    /// </summary>
    [Fact]
    public void Legal_hold_and_redaction_are_critical_under_legal_authority()
    {
        var registry = Registry();

        foreach (var id in new[] { KrptDataLegalHoldHandler.Id, KrptDataRedactionHandler.Id })
        {
            Assert.True(registry.TryGet(id, out var spec));
            Assert.Equal(KrptRisk.Critical, spec.Risk);
            Assert.Equal(KrptAuthorization.LegalAuthority, spec.Authorization);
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
        Assert.True(registry.TryGet(KrptDataRedactionHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDataRedactionHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"deleted\":true}")]
    [InlineData("{\"purged\":true}")]
    [InlineData("{\"redacted\":true}")]
    [InlineData("{\"evidenceDestroyed\":false}")]
    [InlineData("{\"nested\":{\"anonymized\":false}}")]
    public void A_payload_claiming_a_disposal_occurred_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDataGovernanceHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptDataRedactionHandler.Id));

        Assert.Contains("asserts a disposal nothing in this path", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"rowsDeleted\":0}")]
    [InlineData("{\"recordCount\":12}")]
    [InlineData("{\"retentionDays\":2555}")]
    public void A_payload_reporting_an_unmeasured_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptDataGovernanceHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptDataArchiveHandler.Id));
    }

    /// <summary>
    /// A bare number is refused before any name check, because a digit-matching guard also matches
    /// the digits inside a timestamp - and a deleted-row count is just a number.
    /// </summary>
    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDataGovernanceHandlerBase.AssertReportsNoMeasuredFigure(
                "{\"somethingHarmless\":7}", KrptDataArchiveHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_subject_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDataArchiveHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptDataGovernanceHandlerBase.AssertNoRawSubject(
                "{\"subject\":\"" + Subject + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDataLegalHoldHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptDataLegalHoldHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDataAccessRequestHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDataAccessRequestHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_envelope_addressed_to_another_trigger_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptDataArchiveHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptDataArchiveHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptDataRestoreHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
