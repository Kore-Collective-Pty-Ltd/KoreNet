using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptTaxiHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "korenet-mobility-core-0";
    private const string SubjectRef = "taxi-driver-za-7c41e0b9d2";

    private sealed class Sink : IKrptTaxiAuditSink
    {
        public List<KrptTaxiAudit> Events { get; } = [];
        public Func<KrptTaxiAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptTaxiAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryTaxiTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("TAXI"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptTaxiHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptTaxiHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptTaxiHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-taxi-0001",
        CausationId = "cause-taxi-0001",
        IdempotencyKey = "idem-taxi-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = SubjectRef,
        ExternalSystemReferences = [SubjectRef, "ride-batch-4"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_taxi_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("TAXI").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptTaxiHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryTaxiTrigger))]
    public async Task A_sourced_taxi_event_is_recorded_and_no_fare_is_paid(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("TAXI_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "driverVerified", "vehicleRegisteredByHandler",
            "rideStateChangedByHandler", "farePaidByHandler", "settlementPerformedByHandler",
            "locationRecorded", "financialStateChanged", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// PAYMENT is CONTROLLED_EXECUTION at HIGH risk and SETTLEMENT is a RECONCILE. Nothing here
    /// pays a driver, so the mode each trigger declares is exactly the one it must refuse.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryTaxiTrigger))]
    public async Task The_declared_execution_mode_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in new[] { KrptExecutionMode.ControlledExecution, KrptExecutionMode.Reconcile,
            KrptExecutionMode.LiveExecution, KrptExecutionMode.Observe })
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData("", Tenant, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(SubjectRef, "", "TENANT_MISSING")]
    public async Task Unattributable_taxi_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTaxiPaymentHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptTaxiPaymentHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task A_taxi_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTaxiDriverVerifyHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptTaxiDriverVerifyHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryTaxiTrigger))]
    public async Task The_raw_subject_identifier_never_reaches_an_audit_or_a_result(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.DoesNotContain(SubjectRef, result.Detail!, StringComparison.Ordinal);
        Assert.DoesNotContain(SubjectRef, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(SubjectRef), result.Detail!, StringComparison.Ordinal);
    }

    /// <summary>
    /// The ride triggers describe where a named person was taken. An audit record is the wrong
    /// place for that, so location fields are refused outright rather than pseudonymised.
    /// </summary>
    [Theory]
    [InlineData("{\"pickupLocation\":\"reported\"}", "pickupLocation")]
    [InlineData("{\"dropoff\":\"reported\"}", "dropoff")]
    [InlineData("{\"route\":\"reported\"}", "route")]
    [InlineData("{\"address\":\"reported\"}", "address")]
    public void A_payload_naming_a_location_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptTaxiHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptTaxiRideCompleteHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
        Assert.Contains("movements", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"fareAmount\":\"reported\"}", "fareAmount")]
    [InlineData("{\"driverEarnings\":\"reported\"}", "driverEarnings")]
    [InlineData("{\"distance\":\"reported\"}", "distance")]
    public void A_payload_naming_an_uncomputed_fare_figure_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptTaxiHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptTaxiPaymentHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    /// <summary>A coordinate is just a number, which is the other reason numbers are refused.</summary>
    [Theory]
    [InlineData("{\"value\":-33.9249}")]
    [InlineData("{\"nested\":{\"value\":18.4241}}")]
    [InlineData("[{\"value\":120}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptTaxiHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptTaxiRideCompleteHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_subject_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTaxiDriverRegisterHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptTaxiHandlerBase.AssertNoRawSubject($"{{\"driver\":\"{SubjectRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTaxiDisputeHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptTaxiDisputeHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptTaxiPaymentHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptTaxiSettlementHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptTaxiSettlementHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
