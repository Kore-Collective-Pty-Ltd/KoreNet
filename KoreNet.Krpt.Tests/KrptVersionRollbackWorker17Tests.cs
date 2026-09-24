using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptVersionRollbackWorker17Tests
{
    private const string TriggerId = "KRPT.VERSION.ROLLBACK";

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.Validate)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    public async Task Missing_rollback_handler_is_explicitly_unimplemented(KrptExecutionMode mode)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry);
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(TriggerId), mode);

        var result = await dispatcher.DispatchAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotImplemented, result.Refusal);
        Assert.Equal(TriggerId, result.TriggerId);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
        Assert.False(string.IsNullOrWhiteSpace(result.Detail));
        Assert.False(dispatcher.HasHandler(TriggerId));
        Assert.Contains(TriggerId, dispatcher.UnimplementedTriggerIds);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.Validate)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    public async Task Grant_for_another_trigger_never_reaches_rollback_action(KrptExecutionMode mode)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new RollbackExecutionTripwire();
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(TriggerId), mode);
        var grant = new KrptAuthorizationGrant
        {
            TriggerId = "KRPT.VERSION.DEPLOYED",
            CorrelationId = envelope.CorrelationId,
            ApprovalReference = "test-only-not-an-authenticated-approval",
            Approvers = [new KrptApprover { Identity = "fixture-operator", Roles = ["operator"] }],
        };

        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope, grant);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal(TriggerId, result.TriggerId);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
        Assert.Equal(0, handler.Calls);
    }

    [Fact]
    public async Task Canonical_observe_rollback_never_invokes_registered_action()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.Get(TriggerId);
        Assert.Equal(KrptKind.Command, spec.Kind);
        Assert.Equal(KrptRisk.High, spec.Risk);
        Assert.Equal(KrptAuthorization.Operator, spec.Authorization);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.Equal(KrptBoundary.InternalTruth, spec.Boundary);
        var handler = new RollbackExecutionTripwire();
        var envelope = KrptConformanceTests.EnvelopeFor(spec, spec.Mode);

        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
        Assert.Equal(0, handler.Calls);
    }

    [Fact]
    public async Task Cancellation_does_not_reach_rollback_action()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new RollbackExecutionTripwire();
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptDispatcher(registry, [handler]).DispatchAsync(
                KrptConformanceTests.EnvelopeFor(registry.Get(TriggerId), KrptExecutionMode.Observe),
                ct: cancellation.Token));

        Assert.Equal(0, handler.Calls);
    }

    private sealed class RollbackExecutionTripwire : IKrptTriggerHandler
    {
        public string TriggerId => KrptVersionRollbackWorker17Tests.TriggerId;
        public int Calls { get; private set; }

        public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
        {
            Calls++;
            throw new InvalidOperationException("Test tripwire: rollback action must not be invoked.");
        }
    }
}