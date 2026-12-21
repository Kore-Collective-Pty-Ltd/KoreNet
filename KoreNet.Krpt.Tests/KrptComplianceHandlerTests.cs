using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptComplianceHandlerTests
{
    private const string Tenant = "5e1c9f84-2a6b-4d33-9f70-8c41b2e6d509";
    private const string Source = "korenet-screening-bureau-adapter-0";
    private const string Subject = "ba7d41c6-0f52-4e19-8a63-77d9c0b41e28";

    private sealed class Sink : IKrptComplianceAuditSink
    {
        public List<KrptComplianceAudit> Events { get; } = [];
        public Func<KrptComplianceAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptComplianceAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryComplianceTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("COMPLIANCE"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptComplianceHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptComplianceHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptComplianceHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-compliance-0001",
        CausationId = "cause-compliance-0001",
        IdempotencyKey = "idem-compliance-0001",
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
    public void Every_catalog_compliance_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("COMPLIANCE").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptComplianceHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryComplianceTrigger))]
    public async Task A_well_formed_compliance_signal_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("COMPLIANCE_SIGNAL_RECORDED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(Tenant, audit.OrganizationId);
    }

    /// <summary>
    /// The screening outcome is the whole point of the domain and the one thing this project
    /// cannot produce: no watchlist, no bureau, no RPC. A handler that recorded a signal and
    /// published it under a field called `sanctionsCleared` would read downstream as a cleared
    /// subject, which is the failure this domain exists to avoid.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryComplianceTrigger))]
    public async Task No_handler_claims_screening_or_clearance_it_did_not_perform(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        foreach (var negation in KrptComplianceEvidence.RequiredNegations)
        {
            Assert.Contains($"\"{negation}\":false", result.Detail);
        }

        var audit = JsonSerializer.Serialize(sink.Events);
        foreach (var banned in new[]
                 {
                     "riskScore", "risk_score", "matchCount", "sanctionsMatch", "sanctionsCleared",
                     "pepMatch", "watchlistHit", "screeningResult", "kycVerified", "amlCleared",
                 })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", audit, StringComparison.OrdinalIgnoreCase);
        }
    }

    /// <summary>A score or a match count is exactly the shape a fabricated conclusion takes.</summary>
    [Theory]
    [MemberData(nameof(EveryComplianceTrigger))]
    public async Task No_numeric_value_reaches_the_detail_or_the_audit(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        AssertNoNumber(JsonDocument.Parse(result.Detail!).RootElement, "$");
        AssertNoNumber(JsonDocument.Parse(JsonSerializer.Serialize(Assert.Single(sink.Events))).RootElement, "$");
    }

    private static void AssertNoNumber(JsonElement element, string path)
    {
        Assert.True(element.ValueKind != JsonValueKind.Number, path);
        if (element.ValueKind == JsonValueKind.Object)
        {
            foreach (var property in element.EnumerateObject())
            {
                AssertNoNumber(property.Value, $"{path}.{property.Name}");
            }
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
            {
                AssertNoNumber(item, path + "[]");
            }
        }
    }

    [Theory]
    [MemberData(nameof(EveryComplianceTrigger))]
    public async Task The_raw_subject_never_leaves_the_handler(string triggerId)
    {
        var registry = Registry();
        var spec = registry.Get(triggerId);
        Assert.Equal(KrptPii.Classification, spec.DataClassification);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.DoesNotContain(Subject, result.Detail, StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(Subject), result.Detail, StringComparison.Ordinal);
        var audit = Assert.Single(sink.Events);
        Assert.Equal(KrptPii.Reference(Subject), audit.SubjectReference);
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(audit), StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryComplianceTrigger))]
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
    [MemberData(nameof(EveryComplianceTrigger))]
    public async Task Observe_mode_resolves_the_handler_but_does_not_run_it(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { ExecutionMode = KrptExecutionMode.Observe });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// Nothing in this domain actuates. A caller asking for an execution mode that would block,
    /// release or otherwise act on a subject is refused as unauthorized rather than served a
    /// recorded signal that looks like the action was taken.
    /// </summary>
    [Theory]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Reconcile)]
    public async Task An_actuating_execution_mode_is_refused_for_every_trigger(KrptExecutionMode mode)
    {
        var registry = Registry();
        var triggers = registry.InDomain("COMPLIANCE").ToArray();
        Assert.NotEmpty(triggers);

        foreach (var spec in triggers)
        {
            var sink = new Sink();

            var result = await Handler(spec.Id, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, spec.Id);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
            Assert.Empty(sink.Events);
        }
    }

    /// <summary>
    /// The catalog declares EMERGENCY_STOP for BLOCK and APPROVAL_REQUIRED for RELEASE. Running a
    /// handler in its own declared mode is the most plausible way actuation would creep in, so it
    /// is refused explicitly rather than by accident.
    /// </summary>
    [Fact]
    public async Task The_triggers_own_declared_mode_is_refused_when_it_is_not_validate()
    {
        var registry = Registry();
        var actuating = registry.InDomain("COMPLIANCE")
            .Where(spec => spec.Mode != KrptExecutionMode.Validate).ToArray();
        Assert.NotEmpty(actuating);

        foreach (var spec in actuating)
        {
            var sink = new Sink();

            var result = await Handler(spec.Id, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode });

            Assert.False(result.Executed, spec.Id);
            Assert.Equal(
                spec.Mode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                result.Refusal);
            Assert.Empty(sink.Events);
        }
    }

    [Theory]
    [InlineData(null, Tenant, Source, "SUBJECT_MISSING")]
    [InlineData(Subject, null, Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_incomplete_compliance_signal_is_refused_and_still_audited(
        string? subject, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptComplianceSanctionsHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec) with
        {
            EntityId = subject,
            KoreId = null,
            OrganizationId = tenant,
            SourceSystem = source,
        });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(expected, audit.Status);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptComplianceAmlHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec))
                .WaitAsync(KrptTestTimeouts.HarnessGuard));

        Assert.Equal("Compliance audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public void A_screening_claiming_field_name_is_refused()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptComplianceEvidence.AssertMakesNoScreeningClaim(
                """{"sanctionsCleared":true}""", KrptComplianceSanctionsHandler.Id));

        Assert.Contains("sanctionscleared", error.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("screeningPerformedByHandler=false", error.Message, StringComparison.Ordinal);
        Assert.Contains(KrptComplianceSanctionsHandler.Id, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("""{"confidence":0.97}""")]
    [InlineData("""{"hits":[{"weight":3}]}""")]
    public void A_numeric_value_is_refused_wherever_it_appears(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptComplianceEvidence.AssertMakesNoScreeningClaim(payload, KrptCompliancePepHandler.Id));

        Assert.Contains("numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_detail_that_leaves_a_required_negation_unsaid_is_refused()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptComplianceEvidence.AssertDeclaresNoHandlerVerification(
                """{"screeningPerformedByHandler":false}""", KrptComplianceKycHandler.Id));

        Assert.Contains("must", error.Message, StringComparison.Ordinal);
        Assert.Contains(KrptComplianceKycHandler.Id, error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_negation_asserted_as_true_is_refused()
    {
        var detail = JsonSerializer.Serialize(
            KrptComplianceEvidence.RequiredNegations.ToDictionary(name => name, name => true));

        Assert.Throws<InvalidOperationException>(() =>
            KrptComplianceEvidence.AssertDeclaresNoHandlerVerification(detail, KrptComplianceBlockHandler.Id));
    }

    [Fact]
    public async Task Ungated_compliance_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("COMPLIANCE"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var ungated = registry.InDomain("COMPLIANCE").Where(spec => !spec.IsGated).ToArray();
        Assert.NotEmpty(ungated);

        foreach (var spec in ungated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }

    /// <summary>
    /// KRPT.COMPLIANCE.RELEASE declares MAKER_CHECKER, so it is gated. With a registered handler
    /// and no approval it must report "not authorized" - reporting "not implemented" would blame
    /// missing code for a control that is in fact working.
    /// </summary>
    [Fact]
    public async Task A_gated_compliance_trigger_refuses_as_unauthorized_not_unimplemented()
    {
        var registry = Registry();
        var gated = registry.InDomain("COMPLIANCE").Where(spec => spec.IsGated).ToArray();
        Assert.NotEmpty(gated);
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("COMPLIANCE"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        foreach (var spec in gated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.False(result.Executed, spec.Id);
            Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
            Assert.Empty(sink.Events);
        }
    }
}
