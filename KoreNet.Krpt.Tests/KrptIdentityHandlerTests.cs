using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// Drives every declared IDENTITY trigger from the catalog, so a trigger added there without a
/// handler fails here rather than silently going unimplemented.
/// </summary>
public sealed class KrptIdentityHandlerTests
{
    private const string Subject = "KOREID-9f2c4a17-6b83-4d21-9e55-0ac7134bb810";
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";

    private sealed class Sink : IKrptIdentityAuditSink
    {
        public List<KrptIdentityAudit> Events { get; } = [];
        public Func<KrptIdentityAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptIdentityAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    private static IEnumerable<KrptTriggerSpec> IdentitySpecs() => Registry().InDomain("IDENTITY");

    public static TheoryData<string> EveryIdentityTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in IdentitySpecs())
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptIdentityHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptIdentityHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptIdentityHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-identity-0001",
        CausationId = "cause-identity-0001",
        IdempotencyKey = "idem-identity-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        EntityId = Subject,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_identity_trigger_has_a_concrete_handler()
    {
        var declared = IdentitySpecs().Select(spec => spec.Id).OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptIdentityHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryIdentityTrigger))]
    public async Task A_well_formed_identity_event_validates_and_audits(string triggerId)
    {
        var registry = Registry();
        var spec = registry.Get(triggerId);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        var audit = Assert.Single(sink.Events);
        Assert.Equal(Tenant, audit.OrganizationId);
        Assert.Equal("IDENTITY_EVENT_VALIDATED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.StartsWith("krpt.identity.", audit.EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryIdentityTrigger))]
    public async Task The_subject_never_appears_raw_in_the_audit_or_the_detail(string triggerId)
    {
        var registry = Registry();
        var spec = registry.Get(triggerId);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(spec) with { KoreId = Subject, ActorId = Subject });

        Assert.DoesNotContain(Subject, result.Detail ?? string.Empty, StringComparison.Ordinal);
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(sink.Events), StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Subject), Assert.Single(sink.Events).SubjectReference);
    }

    [Theory]
    [MemberData(nameof(EveryIdentityTrigger))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var spec = registry.Get(triggerId);
        var sink = new Sink();
        var escalated = Envelope(spec) with { Risk = KrptRisk.Low, DataClassification = "INTERNAL" };

        var result = await Handler(triggerId, registry, sink).HandleAsync(escalated);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryIdentityTrigger))]
    public async Task Observe_mode_resolves_the_handler_but_does_not_run_it(string triggerId)
    {
        var registry = Registry();
        var spec = registry.Get(triggerId);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(spec) with { ExecutionMode = KrptExecutionMode.Observe });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData(null, null, "SUBJECT_MISSING")]
    [InlineData(Subject, null, "TENANT_MISSING")]
    public async Task An_event_that_asserts_nothing_is_refused_and_still_audited(
        string? entityId, string? organizationId, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptIdentityCreatedHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, KoreId = null, OrganizationId = organizationId });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        var audit = Assert.Single(sink.Events);
        Assert.Equal(expected, audit.Status);
        Assert.EndsWith(".refused", audit.EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_for_a_different_trigger_is_refused()
    {
        var registry = Registry();
        var spec = registry.Get(KrptIdentityCreatedHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptIdentityRevokedHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task Caller_cancellation_is_surfaced_as_cancellation()
    {
        var registry = Registry();
        var spec = registry.Get(KrptIdentityCreatedHandler.Id);
        using var caller = new CancellationTokenSource();
        var sink = new Sink { OnPublish = (_, ct) => { caller.Cancel(); return Task.Delay(Timeout.Infinite, ct); } };

        await Assert.ThrowsAnyAsync<OperationCanceledException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec), caller.Token));
    }

    [Fact]
    public async Task Registered_identity_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry).RegisterIdentityHandlers(registry, sink);

        foreach (var spec in IdentitySpecs().Where(candidate => !candidate.IsGated))
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }

        Assert.NotEmpty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptIdentityCreatedHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Identity audit delivery unconfirmed.", error.Message);
    }
}
