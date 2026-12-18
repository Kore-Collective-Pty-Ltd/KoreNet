using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSagaHandlerTests
{
    private const string Tenant = "c27eb05a-c7cb-4b19-b09c-3dac895eb387";
    private const string Source = "saga-orchestrator-fixture";
    private const string Subject = "saga-reference-fixture";

    private sealed class Sink : IKrptSagaAuditSink
    {
        public List<KrptSagaAudit> Events { get; } = [];

        public Task PublishAsync(KrptSagaAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EverySagaTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("SAGA")) data.Add(spec.Id);
        return data;
    }

    private static KrptExecutionMode AcceptedMode(string triggerId) =>
        triggerId == KrptSagaReconcileHandler.Id
            ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate;

    private static KrptSagaHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = KrptSagaRegistration.SagaHandlerTypes().Single(candidate =>
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptSagaHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-saga-fixture",
        CausationId = "cause-saga-fixture",
        IdempotencyKey = string.Concat("idem-", "saga-", "fixture"),
        ExecutionMode = AcceptedMode(spec.Id),
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = ["participant-reference-fixture"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_saga_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("SAGA").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = KrptSagaRegistration.SagaHandlerTypes()
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();
        Assert.Equal(5, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EverySagaTrigger))]
    public async Task Sourced_observations_record_no_saga_outcome(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();
        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        foreach (var claim in new[] { "compensationExecutedByHandler", "financialEffectReversedByHandler",
            "sagaPausedByHandler", "sagaResumedByHandler", "failureConfirmedByHandler",
            "reconciliationPerformedByHandler", "operatorAuthorityVerified", "makerCheckerVerified" })
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        Assert.DoesNotContain(Subject, result.Detail!, StringComparison.Ordinal);
        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public void Pause_is_operator_but_resume_is_maker_checker()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptSagaPauseHandler.Id, out var pause));
        Assert.True(registry.TryGet(KrptSagaResumeHandler.Id, out var resume));
        Assert.Equal(KrptAuthorization.Operator, pause.Authorization);
        Assert.Equal(KrptAuthorization.MakerChecker, resume.Authorization);
        Assert.Equal(KrptRisk.Critical, pause.Risk);
        Assert.Equal(pause.Risk, resume.Risk);
    }

    [Theory]
    [MemberData(nameof(EverySagaTrigger))]
    public async Task Declared_mutating_modes_are_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var result = await Handler(triggerId, registry, new Sink())
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);
        if (spec.Mode == AcceptedMode(triggerId)) Assert.True(result.Executed);
        else
        {
            Assert.False(result.Executed);
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }
    }

    [Theory]
    [InlineData("{\"compensated\":true}")]
    [InlineData("{\"paused\":true}")]
    [InlineData("{\"amount\":1}")]
    [InlineData("{\"harmless\":7}")]
    public void Unsupported_outcomes_and_numbers_are_rejected(string payload) =>
        Assert.Throws<InvalidOperationException>(() =>
            KrptSagaHandlerBase.AssertCompensatesNothing(payload, KrptSagaCompensateHandler.Id));

    [Fact]
    public void Raw_saga_reference_is_rejected()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptSagaPauseHandler.Id, out var spec));
        Assert.Throws<InvalidOperationException>(() => KrptSagaHandlerBase.AssertNoRawSubject(
            JsonSerializer.Serialize(new { leaked = Subject }), Envelope(spec)));
    }
}