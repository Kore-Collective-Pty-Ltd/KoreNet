using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptTelemetryHandlerTests
{
    private const string Tenant = "5c83d1fe-72ab-4d09-9e14-6b7f2a0c85d3";
    private const string Source = "korenet-telemetry-collector-0";
    private const string Service = "korenet-settlement-api-eu-west-2";

    /// <summary>
    /// The four triggers that carry their own measurement. Each has an evidence-bound handler of
    /// its own, so they are not part of this family.
    /// </summary>
    private static readonly string[] HandledElsewhere =
    [
        "KRPT.OBSERVABILITY.METRIC",
        "KRPT.OBSERVABILITY.SLO_BREACH",
        "KRPT.OBSERVABILITY.LATENCY_BREACH",
        "KRPT.OBSERVABILITY.ERROR_RATE",
    ];

    private sealed class Sink : IKrptTelemetryAuditSink
    {
        public List<KrptTelemetryAudit> Events { get; } = [];
        public Func<KrptTelemetryAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptTelemetryAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryTelemetryTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("OBSERVABILITY")
            .Where(spec => !HandledElsewhere.Contains(spec.Id)))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptTelemetryHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptTelemetryHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptTelemetryHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-telemetry-0001",
        CausationId = "cause-telemetry-0001",
        IdempotencyKey = "idem-telemetry-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Service,
        ExternalSystemReferences = [Service, "trace-9f2c"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_telemetry_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("OBSERVABILITY").Select(spec => spec.Id)
            .Where(id => !HandledElsewhere.Contains(id))
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptTelemetryHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    /// <summary>Guards the exclusion above: silently growing it would hide a missing handler.</summary>
    [Fact]
    public void The_observability_domain_is_four_telemetry_triggers_plus_four_measured_ones()
    {
        var all = Registry().InDomain("OBSERVABILITY").Select(spec => spec.Id).ToArray();

        Assert.Equal(8, all.Length);
        Assert.All(HandledElsewhere, id => Assert.Contains(id, all));
    }

    /// <summary>
    /// The reason these four are worth implementing at all. They declare OBSERVE, which reads like
    /// "never runs" - but KrptDispatcher blocks a caller-selected mode only for a COMMAND declared
    /// OBSERVE, and none of these is a COMMAND. A dispatch under VALIDATE reaches the handler.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryTelemetryTrigger))]
    public async Task The_dispatcher_reaches_the_handler_despite_the_observe_declaration(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.NotEqual(KrptKind.Command, spec.Kind);
        var sink = new Sink();

        var result = await new KrptDispatcher(registry, [Handler(triggerId, registry, sink)])
            .DispatchAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
    }

    [Theory]
    [MemberData(nameof(EveryTelemetryTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_measurement_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("TELEMETRY_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "measurementTakenByHandler", "recoveryConfirmedByHandler",
            "alertRaisedByHandler", "serviceHealthVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryTelemetryTrigger))]
    public async Task The_service_identifier_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Service, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Service),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("subjectReference").GetString());
        Assert.DoesNotContain(Service, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryTelemetryTrigger))]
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

    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Service, "", Source, "TENANT_MISSING")]
    [InlineData(Service, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptObservabilityAlertHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptObservabilityAlertHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"recovered\":true}")]
    [InlineData("{\"healthy\":true}")]
    [InlineData("{\"serviceRestored\":false}")]
    [InlineData("{\"nested\":{\"thresholdExceeded\":false}}")]
    public void A_payload_claiming_a_service_state_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptTelemetryHandlerBase.AssertReportsNoMeasuredFigure(
                payload, KrptObservabilityRecoveryHandler.Id));

        Assert.Contains("asserts a service state nothing in this path", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"latencyMs\":120}")]
    [InlineData("{\"errorRate\":0}")]
    [InlineData("{\"p99\":900}")]
    public void A_payload_reporting_an_unmeasured_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptTelemetryHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptObservabilityLogHandler.Id));
    }

    /// <summary>
    /// A bare number is refused before any name check, because a digit-matching guard also matches
    /// the digits inside a timestamp - and a latency is just a number.
    /// </summary>
    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptTelemetryHandlerBase.AssertReportsNoMeasuredFigure(
                "{\"somethingHarmless\":7}", KrptObservabilityTraceHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_service_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptObservabilityLogHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptTelemetryHandlerBase.AssertNoRawSubject(
                "{\"service\":\"" + Service + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptObservabilityAlertHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptObservabilityAlertHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptObservabilityTraceHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptObservabilityTraceHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Critical }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_envelope_addressed_to_another_trigger_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptObservabilityLogHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptObservabilityLogHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptObservabilityTraceHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
