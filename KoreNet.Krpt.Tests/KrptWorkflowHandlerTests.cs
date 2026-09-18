using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptWorkflowHandlerTests
{
    private const string Tenant = "5c83d1fe-72ab-4d09-9e14-6b7f2a0c85d3";
    private const string Source = "korenet-laura-orchestrator-0";
    private const string Instance = "laura-workflow-instance-7c41d9";

    private sealed class Sink : IKrptWorkflowAuditSink
    {
        public List<KrptWorkflowAudit> Events { get; } = [];
        public Func<KrptWorkflowAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptWorkflowAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryWorkflowTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("LAURA"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptWorkflowHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptWorkflowHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptWorkflowHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-laura-0001",
        CausationId = "cause-laura-0001",
        IdempotencyKey = "idem-laura-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Instance,
        ExternalSystemReferences = [Instance, "step-4"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_laura_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("LAURA").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptWorkflowHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(8, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryWorkflowTrigger))]
    public async Task A_sourced_observation_is_recorded_and_nothing_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("WORKFLOW_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "workflowAdvancedByHandler", "approvalGrantedByHandler",
            "notificationDeliveredByHandler", "escalationRaisedByHandler",
            "humanApprovalVerified", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryWorkflowTrigger))]
    public async Task The_workflow_instance_identifier_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Instance, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Instance),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("subjectReference").GetString());
        Assert.DoesNotContain(Instance, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryWorkflowTrigger))]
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
    /// The domain's one asymmetry. Seven triggers declare VALIDATE and accept it; WORKFLOW_APPROVAL
    /// declares APPROVAL_REQUIRED and refuses it, because a handler that ran on that mode would be
    /// the approval rather than a record of one.
    /// </summary>
    [Fact]
    public async Task Workflow_approval_refuses_the_mode_it_declares()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptLauraWorkflowApprovalHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.ApprovalRequired, spec.Mode);
        Assert.Equal(KrptAuthorization.HumanApproval, spec.Authorization);
        var sink = new Sink();

        var result = await Handler(KrptLauraWorkflowApprovalHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>Guards the asymmetry above: a catalog edit would otherwise go unnoticed.</summary>
    [Fact]
    public void Seven_triggers_declare_validate_and_only_the_approval_does_not()
    {
        var byMode = Registry().InDomain("LAURA").ToLookup(spec => spec.Mode);

        Assert.Equal(7, byMode[KrptExecutionMode.Validate].Count());
        Assert.Equal(KrptLauraWorkflowApprovalHandler.Id,
            Assert.Single(byMode[KrptExecutionMode.ApprovalRequired]).Id);
    }

    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Instance, "", Source, "TENANT_MISSING")]
    [InlineData(Instance, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptLauraWorkflowApprovalHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptLauraWorkflowApprovalHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"approvalGranted\":true}")]
    [InlineData("{\"approved\":false}")]
    [InlineData("{\"notificationDelivered\":true}")]
    [InlineData("{\"escalated\":true}")]
    [InlineData("{\"nested\":{\"workflowCompleted\":false}}")]
    public void A_payload_claiming_an_approval_or_delivery_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptWorkflowHandlerBase.AssertReportsNoMeasuredFigure(
                payload, KrptLauraWorkflowApprovalHandler.Id));

        Assert.Contains("asserts an approval, an advance or a delivery", error.Message,
            StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"stepCount\":4}")]
    [InlineData("{\"durationMs\":1200}")]
    [InlineData("{\"retryCount\":0}")]
    public void A_payload_reporting_an_unmeasured_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptWorkflowHandlerBase.AssertReportsNoMeasuredFigure(
                payload, KrptLauraWorkflowStepHandler.Id));
    }

    /// <summary>
    /// A bare number is refused before any name check, because a digit-matching guard also matches
    /// the digits inside a timestamp - and a step count is just a number.
    /// </summary>
    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptWorkflowHandlerBase.AssertReportsNoMeasuredFigure(
                "{\"somethingHarmless\":7}", KrptLauraNotificationHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_instance_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptLauraWorkflowStartHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptWorkflowHandlerBase.AssertNoRawSubject(
                "{\"instance\":\"" + Instance + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptLauraEscalationHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptLauraEscalationHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptLauraWorkflowFailedHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptLauraWorkflowFailedHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_envelope_addressed_to_another_trigger_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptLauraWorkflowStartHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptLauraWorkflowStartHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptLauraWorkflowStepHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
