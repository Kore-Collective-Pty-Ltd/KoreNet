using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSystemRestartContractTests
{
    private const string TriggerId = "KRPT.SYSTEM.RESTART";

    [Fact]
    public void Restart_inherits_the_current_operator_observe_contract()
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(TriggerId);

        Assert.Equal("SYSTEM", spec.Domain);
        Assert.Equal(KrptKind.Command, spec.Kind);
        Assert.Equal(KrptAuthorization.Operator, spec.Authorization);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.Equal(KrptRisk.Low, spec.Risk);
        Assert.Equal(KrptBoundary.InternalTruth, spec.Boundary);
        Assert.Equal("OPERATIONAL", spec.AuditClassification);
        Assert.Equal("INTERNAL", spec.DataClassification);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.Validate)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    public async Task Unregistered_restart_never_reports_execution(KrptExecutionMode mode)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var envelope = Envelope(registry.Get(TriggerId)) with { ExecutionMode = mode };

        var result = await new KrptDispatcher(registry).DispatchAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotImplemented, result.Refusal);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
        Assert.Equal(TriggerId, result.TriggerId);
    }

    [Fact]
    public async Task Observational_restart_never_invokes_a_registered_handler()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new NeverRunRestartHandler();
        var envelope = Envelope(registry.Get(TriggerId));

        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Equal(0, handler.Calls);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Validate)]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    [InlineData((KrptExecutionMode)999)]
    public async Task Caller_selected_mode_cannot_activate_the_observe_only_restart_command(KrptExecutionMode mode)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new RecordingRestartHandler();
        var envelope = Envelope(registry.Get(TriggerId)) with { ExecutionMode = mode };

        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope);

        Assert.Equal(0, handler.Calls);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
    }

    [Fact]
    public async Task Caller_written_policy_and_grant_cannot_override_the_restart_catalog()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new RecordingRestartHandler();
        var envelope = Envelope(registry.Get(TriggerId)) with
        {
            ExecutionMode = KrptExecutionMode.LiveExecution,
            Kind = KrptKind.Event,
            Authorization = KrptAuthorization.None,
            Boundary = KrptBoundary.AuthorizedAction,
        };
        var grant = new KrptAuthorizationGrant
        {
            TriggerId = TriggerId,
            CorrelationId = envelope.CorrelationId,
            ApprovalReference = "caller-written-not-verified",
            Approvers = [new KrptApprover { Identity = "caller", Roles = ["operator"] }],
        };

        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope, grant);

        Assert.Equal(0, handler.Calls);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
    }

    [Fact]
    public async Task Cancelled_restart_never_invokes_a_registered_handler()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new NeverRunRestartHandler();
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptDispatcher(registry, [handler]).DispatchAsync(
                Envelope(registry.Get(TriggerId)), ct: cancellation.Token));

        Assert.Equal(0, handler.Calls);
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "restart-test-event",
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "restart-test-correlation",
        CausationId = "restart-test-cause",
        IdempotencyKey = "restart-test-idempotency",
        ExecutionMode = spec.Mode,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        CreatedAt = DateTimeOffset.Parse("2026-09-14T00:00:00Z"),
    };

    private sealed class NeverRunRestartHandler : IKrptTriggerHandler
    {
        public string TriggerId => KrptSystemRestartContractTests.TriggerId;
        public int Calls { get; private set; }

        public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
        {
            Calls++;
            throw new InvalidOperationException("An observational restart must not invoke its handler.");
        }
    }

    private sealed class RecordingRestartHandler : IKrptTriggerHandler
    {
        public string TriggerId => KrptSystemRestartContractTests.TriggerId;
        public int Calls { get; private set; }

        public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
        {
            Calls++;
            return Task.FromResult(KrptDispatchResult.Ran(TriggerId, envelope.CorrelationId));
        }
    }
}