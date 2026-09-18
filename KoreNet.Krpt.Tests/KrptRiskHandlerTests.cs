using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRiskHandlerTests
{
    private const string Tenant = "9e2b47c1-08da-4f35-b76e-51c9a30d8f62";
    private const string Source = "korenet-risk-engine-1";
    private const string Subject = "risk-subject-3b7e19dc";

    private sealed class Sink : IKrptRiskAuditSink
    {
        public List<KrptRiskAudit> Events { get; } = [];
        public Func<KrptRiskAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptRiskAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryRiskTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("RISK"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptRiskHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptRiskHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptRiskHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-risk-0001",
        CausationId = "cause-risk-0001",
        IdempotencyKey = "idem-risk-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "engine-run-22"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_risk_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("RISK").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptRiskHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(4, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryRiskTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_assessment_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("RISK_CLASSIFICATION_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "riskAssessedByHandler", "sanctionsCheckedByHandler",
            "counterpartyCheckedByHandler", "velocityCheckedByHandler",
            "escalationRaisedByHandler", "classificationReliedUpon" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryRiskTrigger))]
    public async Task The_classified_subject_is_pseudonymised(string triggerId)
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
    [MemberData(nameof(EveryRiskTrigger))]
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

    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Subject, "", Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRiskLowHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptRiskLowHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The domain's specific hazard: the triggers are named after severities, so a payload that
    /// also states a decision turns a record of a classification into the classification.
    /// </summary>
    [Theory]
    [InlineData("{\"riskBand\":\"LOW\"}")]
    [InlineData("{\"classification\":\"LOW\"}")]
    [InlineData("{\"approved\":true}")]
    [InlineData("{\"sanctionsClear\":true}")]
    [InlineData("{\"cleared\":true}")]
    [InlineData("{\"nested\":{\"denied\":false}}")]
    public void A_payload_stating_a_risk_decision_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptRiskHandlerBase.AssertClassifiesNothing(payload, KrptRiskLowHandler.Id));

        Assert.Contains("states a risk decision", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"riskScore\":87}")]
    [InlineData("{\"velocityCount\":12}")]
    [InlineData("{\"exposureAmount\":5000}")]
    public void A_payload_reporting_an_uncomputed_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptRiskHandlerBase.AssertClassifiesNothing(payload, KrptRiskHighHandler.Id));
    }

    /// <summary>A risk score is a bare number, so the numeric guard runs before any name check.</summary>
    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptRiskHandlerBase.AssertClassifiesNothing(
                "{\"somethingHarmless\":7}", KrptRiskMediumHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_subject_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRiskCriticalHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptRiskHandlerBase.AssertNoRawSubject(
                "{\"party\":\"" + Subject + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRiskCriticalHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptRiskCriticalHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRiskHighHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptRiskHighHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// Each trigger's declared risk must match its name, and an envelope claiming LOW cannot be
    /// handled by the HIGH handler. Both directions are checked because the severity is the only
    /// thing distinguishing these four triggers from one another.
    /// </summary>
    [Fact]
    public void Each_trigger_declares_the_severity_its_name_states()
    {
        var registry = Registry();
        foreach (var (id, risk) in new[]
        {
            (KrptRiskLowHandler.Id, KrptRisk.Low),
            (KrptRiskMediumHandler.Id, KrptRisk.Medium),
            (KrptRiskHighHandler.Id, KrptRisk.High),
            (KrptRiskCriticalHandler.Id, KrptRisk.Critical),
        })
        {
            Assert.True(registry.TryGet(id, out var spec));
            Assert.Equal(risk, spec.Risk);
            Assert.Equal("REGULATED", spec.AuditClassification);
        }
    }

    [Fact]
    public async Task An_envelope_addressed_to_another_severity_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRiskLowHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptRiskLowHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptRiskCriticalHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
