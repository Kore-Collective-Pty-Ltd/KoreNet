using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemFailsafeContractTests
{
    private const string TriggerId = "KRPT.SYSTEM.FAILSAFE";

    [Fact]
    public void Failsafe_preserves_canonical_command_metadata_and_inheritance()
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(TriggerId);

        Assert.Equal("SYSTEM", spec.Domain);
        Assert.Equal(KrptKind.Command, spec.Kind);
        Assert.Equal(KrptRisk.High, spec.Risk);
        Assert.Equal(KrptAuthorization.Service, spec.Authorization);
        Assert.Equal(KrptExecutionMode.ControlledExecution, spec.Mode);
        Assert.Equal(KrptBoundary.InternalTruth, spec.Boundary);
        Assert.Equal("OPERATIONAL", spec.AuditClassification);
        Assert.Equal("INTERNAL", spec.DataClassification);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Validate)]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    public async Task Unregistered_failsafe_returns_missing_implementation_not_success(
        KrptExecutionMode mode)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry);
        var envelope = KrptConformanceTests.EnvelopeFor(registry.Get(TriggerId), mode);

        var result = await dispatcher.DispatchAsync(envelope);

        Assert.False(dispatcher.HasHandler(TriggerId));
        Assert.Contains(TriggerId, dispatcher.UnimplementedTriggerIds);
        Assert.DoesNotContain(TriggerId, dispatcher.ImplementedTriggerIds);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotImplemented, result.Refusal);
        Assert.Equal(TriggerId, result.TriggerId);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
        Assert.Contains("no handler is registered", result.Detail);
    }

    [Fact]
    public async Task Grant_for_emergency_stop_cannot_authorize_failsafe()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry);
        var envelope = KrptConformanceTests.EnvelopeFor(
            registry.Get(TriggerId), KrptExecutionMode.ControlledExecution);
        var unrelatedGrant = new KrptAuthorizationGrant
        {
            TriggerId = "KRPT.SYSTEM.EMERGENCY_STOP",
            CorrelationId = envelope.CorrelationId,
            ApprovalReference = "test-only-unverified-grant",
            Approvers = [],
        };

        var result = await dispatcher.DispatchAsync(envelope, unrelatedGrant);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal(TriggerId, result.TriggerId);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
        Assert.Contains("cannot authorize", result.Detail);
        Assert.False(dispatcher.HasHandler(TriggerId));
    }

    [Fact]
    public async Task Concurrent_duplicates_remain_unimplemented_without_promoting_evidence()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry);
        var envelope = KrptConformanceTests.EnvelopeFor(
            registry.Get(TriggerId), KrptExecutionMode.ControlledExecution) with
        {
            OrganizationId = "test-only-tenant",
            EntityId = "test-only-system",
            SourceSystem = "test-only-source",
            SourceEventId = "test-only-event",
            CausationId = "test-only-cause",
            EvidenceReferences = ["test-only-unverified-evidence"],
        };
        var original = envelope with { };

        var results = await Task.WhenAll(Enumerable.Range(0, 16)
            .Select(_ => Task.Run(() => dispatcher.DispatchAsync(envelope))));

        Assert.All(results, result =>
        {
            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.NotImplemented, result.Refusal);
            Assert.Equal(envelope.CorrelationId, result.CorrelationId);
            Assert.Equal(TriggerId, result.TriggerId);
        });
        Assert.Equal(original, envelope);
        Assert.Equal(KrptOutcome.Pending, envelope.Outcome);
        Assert.Equal(KrptReconciliationStatus.NotReconciled, envelope.ReconciliationStatus);
        Assert.Equal(KrptBoundary.InternalTruth, envelope.Boundary);
        Assert.Equal("test-only-unverified-evidence", Assert.Single(envelope.EvidenceReferences));
        Assert.Empty(dispatcher.ImplementedTriggerIds);
    }

    [Fact]
    public async Task Cancelled_failsafe_dispatch_does_not_return_a_success_or_refusal()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry);
        var envelope = KrptConformanceTests.EnvelopeFor(
            registry.Get(TriggerId), KrptExecutionMode.ControlledExecution);
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            dispatcher.DispatchAsync(envelope, ct: cancellation.Token));
    }
}