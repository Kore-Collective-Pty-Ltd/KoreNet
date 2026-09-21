using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRailsHandlerTests
{
    private const string Tenant = "e7c1a94b-3d62-4f08-b5ac-91de2f470a63";
    private const string Source = "korenet-railsync-core-0";
    private const string SubjectRef = "rails-adapter-za-7c41e0b9d2";

    private sealed class Sink : IKrptRailsAuditSink
    {
        public List<KrptRailsAudit> Events { get; } = [];
        public Func<KrptRailsAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptRailsAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryRailsTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("RAILS"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptRailsHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptRailsHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptRailsHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-rails-0001",
        CausationId = "cause-rails-0001",
        IdempotencyKey = "idem-rails-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = SubjectRef,
        ExternalSystemReferences = [SubjectRef, "rail-batch-4"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_rails_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("RAILS").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptRailsHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryRailsTrigger))]
    public async Task A_sourced_rail_event_is_recorded_and_no_rail_is_connected(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("RAIL_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "adapterRegisteredByHandler", "railConnectedByHandler",
            "railDisconnectedByHandler", "messageTransmittedByHandler", "messageValidatedByHandler",
            "reconciliationPerformedByHandler", "adapterAuthorizationVerified", "financialStateChanged",
            "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// Only Validate is accepted, so every other mode in the enum has to be refused - including
    /// Mirror and Propose, which no RAILS trigger declares but the envelope can still carry.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryRailsTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(m => m != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// REGISTER declares APPROVAL_REQUIRED, MESSAGE_RECEIVED declares OBSERVE and RECONCILE
    /// declares RECONCILE. Nothing here registers an adapter or reconciles rail traffic, so for
    /// those three the mode the catalog declares is exactly the one the handler must refuse.
    /// Driven off the catalog so it cannot quietly become vacuous if a declared mode changes.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryRailsTrigger))]
    public async Task A_trigger_declaring_a_mode_other_than_validate_refuses_its_own_mode(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        if (spec.Mode == KrptExecutionMode.Validate)
        {
            return;
        }

        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode });

        Assert.False(result.Executed, $"{triggerId} performed its declared {spec.Mode}");
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>Guards the test above: if the catalog stopped declaring these, it would pass trivially.</summary>
    [Fact]
    public void The_catalog_still_declares_the_modes_this_domain_refuses()
    {
        var registry = Registry();
        var declared = registry.InDomain("RAILS")
            .Where(s => s.Mode != KrptExecutionMode.Validate)
            .ToDictionary(s => s.Id, s => s.Mode);

        Assert.Equal(KrptExecutionMode.ApprovalRequired, declared[KrptRailsRegisterHandler.Id]);
        Assert.Equal(KrptExecutionMode.Observe, declared[KrptRailsMessageReceivedHandler.Id]);
        Assert.Equal(KrptExecutionMode.Reconcile, declared[KrptRailsReconcileHandler.Id]);
    }

    [Theory]
    [InlineData("", Tenant, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(SubjectRef, "", "TENANT_MISSING")]
    public async Task Unattributable_rail_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRailsConnectHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptRailsConnectHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task A_rail_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRailsMessageValidatedHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptRailsMessageValidatedHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryRailsTrigger))]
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
    /// Adapter lifecycle events are where connection material would appear. An audit bus is the
    /// wrong place for it, so these are refused outright rather than pseudonymised.
    /// </summary>
    [Theory]
    [InlineData("{\"endpoint\":\"reported\"}", "endpoint")]
    [InlineData("{\"certificate\":\"reported\"}", "certificate")]
    [InlineData("{\"apiKey\":\"reported\"}", "apiKey")]
    [InlineData("{\"connectionString\":\"reported\"}", "connectionString")]
    public void A_payload_naming_connection_material_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptRailsHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptRailsConnectHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
        Assert.Contains("connection material", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"amount\":\"reported\"}", "amount")]
    [InlineData("{\"messageCount\":\"reported\"}", "messageCount")]
    [InlineData("{\"throughput\":\"reported\"}", "throughput")]
    public void A_payload_naming_an_uncomputed_rail_figure_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptRailsHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptRailsReconcileHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    /// <summary>A port is just a number, which is the other reason numbers are refused.</summary>
    [Theory]
    [InlineData("{\"value\":443}")]
    [InlineData("{\"nested\":{\"value\":1.25}}")]
    [InlineData("[{\"value\":120}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptRailsHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptRailsStatusChangedHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_subject_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRailsRegisterHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptRailsHandlerBase.AssertNoRawSubject($"{{\"adapter\":\"{SubjectRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRailsDisconnectHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptRailsDisconnectHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptRailsConnectHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptRailsMessageRejectedHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptRailsMessageRejectedHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
