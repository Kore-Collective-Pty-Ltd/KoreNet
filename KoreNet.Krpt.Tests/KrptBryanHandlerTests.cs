using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptBryanHandlerTests
{
    private const string Tenant = "9c31ab07-4e2d-4f61-b8a5-27de0f4c1b93";
    private const string Source = "korenet-bryan-analyser-1";
    private const string Subject = "bryan-subject-4af10c92";

    private sealed class Sink : IKrptBryanAuditSink
    {
        public List<KrptBryanAudit> Events { get; } = [];
        public Func<KrptBryanAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptBryanAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryBryanTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("BRYAN"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptBryanHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptBryanHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptBryanHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-bryan-0001",
        CausationId = "cause-bryan-0001",
        IdempotencyKey = "idem-bryan-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "advice-ref-42"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_bryan_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("BRYAN").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptBryanHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(8, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryBryanTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_decision_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("ADVISORY_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "riskAssessedByHandler", "anomalyConfirmedByHandler",
            "recommendationMadeByHandler", "escalationRaisedByHandler", "executionProposedByHandler",
            "executionBlockedByHandler", "approvalGrantedByHandler",
            "policyControlEvaluatedByHandler", "humanApprovalVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryBryanTrigger))]
    public async Task The_advised_subject_is_pseudonymised(string triggerId)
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
    [MemberData(nameof(EveryBryanTrigger))]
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
    /// The domain's own sentence, enforced. HUMAN_APPROVAL_REQUIRED is the one trigger declaring
    /// APPROVAL_REQUIRED under HUMAN_APPROVAL, and a handler that ran on that mode would be the
    /// approval - the silent bypass of a policy control the catalog forbids.
    /// </summary>
    [Fact]
    public async Task Human_approval_required_refuses_its_own_mode_rather_than_become_the_approval()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptBryanHumanApprovalRequiredHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.ApprovalRequired, spec.Mode);
        Assert.Equal(KrptAuthorization.HumanApproval, spec.Authorization);
        Assert.Equal(KrptRisk.Critical, spec.Risk);
        var sink = new Sink();

        var result = await Handler(KrptBryanHumanApprovalRequiredHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// Both are CRITICAL and both are PROPOSE. A proposal to execute is not an execution, and a
    /// record of a blocked execution is not a block - nothing in this path can do either.
    /// </summary>
    [Theory]
    [InlineData("KRPT.BRYAN.EXECUTION_PROPOSAL")]
    [InlineData("KRPT.BRYAN.EXECUTION_BLOCKED")]
    public async Task The_execution_triggers_propose_and_never_execute(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.Equal(KrptExecutionMode.Propose, spec.Mode);
        Assert.Equal(KrptRisk.Critical, spec.Risk);
        var sink = new Sink();

        var refused = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.False(refused.Executed);
        Assert.Equal("UNSUPPORTED_MODE", refused.Detail);

        var recorded = await Handler(triggerId, registry, new Sink())
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);
        var detail = JsonDocument.Parse(recorded.Detail!).RootElement;
        Assert.False(detail.GetProperty("executionProposedByHandler").GetBoolean());
        Assert.False(detail.GetProperty("executionBlockedByHandler").GetBoolean());
    }

    /// <summary>
    /// Guards the posture that explains the family-local subject guard: every BRYAN trigger is
    /// OPERATIONAL over INTERNAL data, so KrptPii.AssertNoRawSubject never engages and
    /// KrptBryanHandlerBase.AssertNoRawSubject is what actually carries the rule. A catalog edit
    /// that changed either classification would change which guard is load-bearing.
    /// </summary>
    [Fact]
    public void The_whole_domain_is_operational_over_internal_data()
    {
        foreach (var spec in Registry().InDomain("BRYAN"))
        {
            Assert.Equal("OPERATIONAL", spec.AuditClassification);
            Assert.Equal("INTERNAL", spec.DataClassification);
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
        Assert.True(registry.TryGet(KrptBryanRiskAssessHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptBryanRiskAssessHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"approved\":true}")]
    [InlineData("{\"blocked\":true}")]
    [InlineData("{\"overridden\":true}")]
    [InlineData("{\"waived\":true}")]
    [InlineData("{\"nested\":{\"escalated\":false}}")]
    public void A_payload_asserting_a_policy_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptBryanHandlerBase.AssertBypassesNoControl(payload, KrptBryanExecutionProposalHandler.Id));

        Assert.Contains("asserts a policy outcome", error.Message, StringComparison.Ordinal);
    }

    /// <summary>
    /// No figure survives, but the two guards give different reasons. A field the domain names
    /// (riskScore, confidence) is refused for asserting a figure the handler never computed;
    /// anything else is refused by the numeric guard itself, which is what makes the cover absolute.
    /// </summary>
    [Theory]
    [InlineData("{\"riskScore\":0.92}")]
    [InlineData("{\"confidence\":1}")]
    [InlineData("{\"somethingHarmless\":7}")]
    public void No_numeric_value_survives_however_the_field_is_named(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptBryanHandlerBase.AssertBypassesNoControl(payload, KrptBryanRiskAssessHandler.Id));
    }

    [Fact]
    public void An_unnamed_number_is_refused_by_the_numeric_guard_itself()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptBryanHandlerBase.AssertBypassesNoControl(
                "{\"somethingHarmless\":7}", KrptBryanRiskAssessHandler.Id));

        Assert.Contains("a score is the advice itself", error.Message, StringComparison.Ordinal);
    }

    /// <summary>The emitted detail must survive the family's own guards - a "we did not do this"
    /// flag that collided with the outcome blocklist would make every dispatch throw.</summary>
    [Fact]
    public async Task The_emitted_detail_passes_the_guards_it_is_published_through()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptBryanRecommendHandler.Id, out var spec));

        var result = await Handler(KrptBryanRecommendHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        KrptBryanHandlerBase.AssertBypassesNoControl(result.Detail, KrptBryanRecommendHandler.Id);
        KrptBryanHandlerBase.AssertNoRawSubject(result.Detail, Envelope(spec));
    }

    [Fact]
    public void A_payload_carrying_the_raw_subject_reference_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptBryanAnalyzeHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptBryanHandlerBase.AssertNoRawSubject(
                "{\"subject\":\"" + Subject + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptBryanEscalateHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptBryanEscalateHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptBryanAnomalyHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptBryanAnomalyHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>EXECUTION_PROPOSAL and EXECUTION_BLOCKED share a risk and a mode; an envelope for
    /// one must never be handled by the other.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_step_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptBryanExecutionProposalHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptBryanExecutionProposalHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptBryanExecutionBlockedHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
