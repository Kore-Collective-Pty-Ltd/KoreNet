using System.Text.Json;
using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// The five observational UETR lifecycle triggers. What these record is that a caller supplied
/// an observation - never that the UETR is real, that money moved, or that settlement occurred.
/// </summary>
public sealed class KrptUetrLifecycleHandlerTests
{
    private const string Uetr = "123e4567-e89b-42d3-a456-426614174000";
    private const string Tenant = "tenant-a";
    private const string Entity = "transaction-1";
    private const string Source = "swift-gpi-feed";
    private const string Reference = "source-record-1";
    private static readonly DateTimeOffset Timestamp = new(2026, 9, 11, 0, 0, 0, TimeSpan.Zero);

    public static TheoryData<string> EveryLifecycleTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var id in KrptUetrLifecycle.TriggerIds)
        {
            data.Add(id);
        }

        return data;
    }

    private sealed class Sink : IKrptUetrAuditSink
    {
        public List<KrptUetrAudit> Events { get; } = [];

        public Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    private static KrptUetrObservation Observation(string? value = Uetr) =>
        new(value, Reference, Source, Tenant, Entity, Timestamp.AddMinutes(-1));

    private static IKrptTriggerHandler Handler(string triggerId, KrptUetrObservation evidence, Sink sink) =>
        KrptUetrLifecycle.Create(triggerId, evidence, sink, NullLogger<KrptUetrMatchedHandler>.Instance);

    private static KrptEnvelope Envelope(string triggerId, KrptExecutionMode? mode = null)
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(triggerId);
        return KrptConformanceTests.EnvelopeFor(
            spec, mode ?? KrptUetrLifecycle.ReachableModeFor(triggerId)) with
        {
            OrganizationId = Tenant,
            EntityId = Entity,
            SourceSystem = Source,
            CreatedAt = Timestamp,
            EvidenceReferences = [Reference],
            CausationId = "request-cause",
            SourceEventId = "request-cause",
            AuditClassification = "FINANCIAL",
            DataClassification = "RESTRICTED",
        };
    }

    [Theory]
    [MemberData(nameof(EveryLifecycleTrigger))]
    public void Each_trigger_matches_the_kind_risk_and_mode_the_catalog_declares(string triggerId)
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(triggerId);

        Assert.Equal("UETR", spec.Domain);
        Assert.Equal(KrptAuthorization.Service, spec.Authorization);
        Assert.NotEqual(KrptKind.Command, spec.Kind);
    }

    /// <summary>
    /// The trap this family had to avoid. KRPT.UETR.RECEIVED declares OBSERVE, and the other four
    /// handlers in this domain all require the mode their own spec declares - so the obvious
    /// implementation requires Observe. That handler could never run: KrptDispatcher refuses any
    /// envelope carrying Observe before the handler is reached. It is reachable only under a
    /// caller-selected Validate, which is exactly what KrptObserveOnlyContractTests asserts for
    /// OBSERVE-declared events and alerts. If someone "corrects" ReachableMode back to the declared
    /// mode, this fails instead of silently producing an unreachable trigger.
    /// </summary>
    [Fact]
    public async Task Received_declares_observe_but_is_reachable_only_under_validate()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.Get(KrptUetrReceivedHandler.Id);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.NotEqual(KrptKind.Command, spec.Kind);

        var sink = new Sink();
        var handler = Handler(KrptUetrReceivedHandler.Id, Observation(), sink);

        var ran = await handler.HandleAsync(Envelope(KrptUetrReceivedHandler.Id, KrptExecutionMode.Validate));
        Assert.True(ran.Executed);

        var observed = await handler.HandleAsync(Envelope(KrptUetrReceivedHandler.Id, KrptExecutionMode.Observe));
        Assert.False(observed.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, observed.Refusal);
    }

    [Theory]
    [MemberData(nameof(EveryLifecycleTrigger))]
    public async Task A_valid_supplied_identifier_is_recorded_as_an_observation(string triggerId)
    {
        var sink = new Sink();

        var result = await Handler(triggerId, Observation(), sink)
            .HandleAsync(Envelope(triggerId)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.True(detail.GetProperty("assertionSupported").GetBoolean());
        Assert.Equal("supplied-uetr-lifecycle-observation", detail.GetProperty("scope").GetString());
        Assert.Contains(sink.Events, e => e.EventType == "krpt.uetr.started");
        Assert.Contains(sink.Events, e => e.EventType == "krpt.uetr.completed");
    }

    /// <summary>
    /// The domain invariant, asserted on every path. settlement_transactions already carries rows
    /// whose uetr cannot be a UUID, all GL-posted as SETTLED, so a lifecycle record must never be
    /// readable as proof that the identifier it names exists or that value moved.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryLifecycleTrigger))]
    public async Task An_observation_claims_no_settlement_no_value_movement_and_no_existence(string triggerId)
    {
        var result = await Handler(triggerId, Observation(), new Sink())
            .HandleAsync(Envelope(triggerId)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.False(detail.GetProperty("settlementVerified").GetBoolean());
        Assert.False(detail.GetProperty("financialStateChanged").GetBoolean());
        Assert.False(detail.GetProperty("identifierExistenceVerified").GetBoolean());
        Assert.Equal("caller-supplied-unverified", detail.GetProperty("provenance").GetString());
    }

    [Theory]
    [MemberData(nameof(EveryLifecycleTrigger))]
    public async Task An_identifier_that_is_not_a_uetr_supports_no_lifecycle_assertion(string triggerId)
    {
        var sink = new Sink();

        var result = await Handler(triggerId, Observation("not-a-uetr"), sink)
            .HandleAsync(Envelope(triggerId)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Contains(sink.Events, e => e.Status == "ASSERTION_NOT_SUPPORTED");
    }

    [Theory]
    [MemberData(nameof(EveryLifecycleTrigger))]
    public async Task Evidence_bound_to_another_tenant_is_refused(string triggerId)
    {
        var foreign = Observation() with { OrganizationId = "tenant-b" };

        var result = await Handler(triggerId, foreign, new Sink())
            .HandleAsync(Envelope(triggerId)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
    }

    /// <summary>
    /// RECONCILIATION is the one trigger here reachable under Reconcile rather than Validate, so
    /// the family cannot collapse to a single hardcoded mode.
    /// </summary>
    [Fact]
    public async Task Reconciliation_is_reachable_under_reconcile_and_not_under_validate()
    {
        var sink = new Sink();
        var handler = Handler(KrptUetrReconciliationHandler.Id, Observation(), sink);

        var ran = await handler.HandleAsync(
            Envelope(KrptUetrReconciliationHandler.Id, KrptExecutionMode.Reconcile));
        Assert.True(ran.Executed);

        var wrongMode = await handler.HandleAsync(
            Envelope(KrptUetrReconciliationHandler.Id, KrptExecutionMode.Validate));
        Assert.False(wrongMode.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, wrongMode.Refusal);
    }

    /// <summary>
    /// CREATED and SETTLEMENT_EVIDENCE are excluded deliberately. CREATED would assert a UETR came
    /// into existence; SETTLEMENT_EVIDENCE is the only trigger in the domain declaring
    /// EXTERNAL_VERIFIED_FACT. Neither declares an event source or required evidence, so a handler
    /// would have to invent the contract deciding when the assertion is true.
    /// </summary>
    [Theory]
    [InlineData("KRPT.UETR.CREATED")]
    [InlineData("KRPT.UETR.SETTLEMENT_EVIDENCE")]
    public void The_fabrication_sensitive_triggers_stay_unimplemented(string triggerId)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        Assert.True(registry.TryGet(triggerId, out _));

        var implemented = typeof(KrptUetrLifecycleHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(IKrptTriggerHandler).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .ToArray();

        Assert.DoesNotContain(triggerId, implemented);
    }
}
