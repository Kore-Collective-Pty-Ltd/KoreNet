using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptParticipantHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "korenet-onboarding-registry-0";
    private const string ParticipantRef = "participant-absa-za-7c41e0b9";

    private sealed class Sink : IKrptParticipantAuditSink
    {
        public List<KrptParticipantAudit> Events { get; } = [];
        public Func<KrptParticipantAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptParticipantAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryParticipantTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("PARTICIPANT"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptParticipantHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptParticipantHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptParticipantHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-participant-0001",
        CausationId = "cause-participant-0001",
        IdempotencyKey = "idem-participant-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = ParticipantRef,
        ExternalSystemReferences = [ParticipantRef, "onboarding-cohort-2"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_participant_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("PARTICIPANT").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptParticipantHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryParticipantTrigger))]
    public async Task A_sourced_onboarding_event_is_recorded_and_nobody_is_admitted(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("PARTICIPANT_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "participantOnboardedByHandler", "participantSuspendedByHandler",
            "participantOffboardedByHandler", "dueDiligenceCompleted", "legalReviewCompleted",
            "technicalReviewCompleted", "sanctionsScreened", "financialStateChanged",
            "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// PILOT is CONTROLLED_EXECUTION, LIVE is LIVE_EXECUTION and SUSPENDED is an EMERGENCY_STOP
    /// command. A handler here admits and suspends nobody, so the mode its own trigger declares is
    /// exactly the one it must refuse.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryParticipantTrigger))]
    public async Task The_declared_execution_mode_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in new[] { KrptExecutionMode.ControlledExecution, KrptExecutionMode.LiveExecution,
            KrptExecutionMode.EmergencyStop, KrptExecutionMode.Mirror, KrptExecutionMode.Observe })
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData("", Tenant, "PARTICIPANT_REFERENCE_MISSING")]
    [InlineData(ParticipantRef, "", "TENANT_MISSING")]
    public async Task Unattributable_onboarding_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptParticipantLiveHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptParticipantLiveHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_onboarding_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptParticipantDueDiligenceHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptParticipantDueDiligenceHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryParticipantTrigger))]
    public async Task The_raw_participant_identifier_never_reaches_an_audit_or_a_result(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.DoesNotContain(ParticipantRef, result.Detail!, StringComparison.Ordinal);
        Assert.DoesNotContain(ParticipantRef, JsonSerializer.Serialize(sink.Events.Single()),
            StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(ParticipantRef), result.Detail!, StringComparison.Ordinal);
    }

    /// <summary>
    /// DUE_DILIGENCE and the review triggers read as findings. Nothing here screened anyone, so a
    /// reported score or match must not be republished as KoreNet's own assessment.
    /// </summary>
    [Theory]
    [InlineData("{\"riskScore\":\"reported\"}", "riskScore")]
    [InlineData("{\"sanctionsMatch\":\"reported\"}", "sanctionsMatch")]
    [InlineData("{\"pepMatch\":\"reported\"}", "pepMatch")]
    public void A_payload_naming_an_unmade_screening_finding_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptParticipantHandlerBase.AssertReportsNoMeasuredFigure(payload,
                KrptParticipantDueDiligenceHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"score\":88}")]
    [InlineData("{\"nested\":{\"value\":0.91}}")]
    [InlineData("[{\"value\":3}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptParticipantHandlerBase.AssertReportsNoMeasuredFigure(payload,
                KrptParticipantDueDiligenceHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_participant_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptParticipantProspectHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptParticipantHandlerBase.AssertNoRawSubject(
                $"{{\"participant\":\"{ParticipantRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptParticipantSuspendedHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptParticipantSuspendedHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptParticipantLiveHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptParticipantOffboardedHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptParticipantOffboardedHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
