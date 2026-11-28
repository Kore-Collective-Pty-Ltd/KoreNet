using FluentAssertions;
using KoreNet.Common.Eventing;
using KoreNet.Settlement.StateMachine.Models;
using KoreNet.Settlement.StateMachine.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KoreNet.Settlement.StateMachine.Tests;

/// <summary>
/// Verifies the allowed-transition table: valid moves succeed; invalid moves are rejected.
/// </summary>
public class SettlementStateMachineTests
{
    private readonly Mock<ISettlementRepository> _repo = new();
    private readonly Mock<IEventPublisher> _publisher  = new();
    private readonly Mock<ILogger<SettlementStateMachineService>> _log = new();

    private SettlementStateMachineService BuildSvc() =>
        new(_repo.Object, _publisher.Object, _log.Object);

    private SettlementRecord MakeRecord(string id, SettlementState state) => new()
    {
        Id              = id,
        TxIntentId      = $"intent-{id}",
        RouteDecisionId = $"route-{id}",
        CorrelationId   = $"corr-{id}",
        State           = state
    };

    private void SetupRepo(SettlementRecord record)
    {
        _repo.Setup(r => r.GetAsync(record.Id, It.IsAny<CancellationToken>()))
             .ReturnsAsync(record);
        _repo.Setup(r => r.SaveAsync(It.IsAny<SettlementRecord>(), It.IsAny<CancellationToken>()))
             .Returns(Task.CompletedTask);
        _publisher.Setup(p => p.PublishAsync(
                It.IsAny<EventEnvelope>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        _publisher.Setup(p => p.PublishErrorAsync(
                It.IsAny<ErrorEvent>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
    }

    // ── Valid transition path ─────────────────────────────────────────────────

    [Theory]
    [InlineData(SettlementState.Created,          SettlementState.Routed)]
    [InlineData(SettlementState.Routed,           SettlementState.Reserved)]
    [InlineData(SettlementState.Reserved,         SettlementState.Executing)]
    [InlineData(SettlementState.Executing,        SettlementState.AwaitingFinality)]
    [InlineData(SettlementState.AwaitingFinality, SettlementState.Settled)]
    public async Task ValidTransition_Succeeds(SettlementState from, SettlementState to)
    {
        var record = MakeRecord("s-001", from);
        SetupRepo(record);
        var svc = BuildSvc();

        var result = await svc.TransitionAsync(record.Id, to);

        result.State.Should().Be(to);
        result.Transitions.Should().ContainSingle(t => t.From == from && t.To == to);
    }

    // ── Any state → Failed is always valid ───────────────────────────────────

    [Theory]
    [InlineData(SettlementState.Created)]
    [InlineData(SettlementState.Routed)]
    [InlineData(SettlementState.Reserved)]
    [InlineData(SettlementState.Executing)]
    [InlineData(SettlementState.AwaitingFinality)]
    public async Task AnyActiveState_CanTransitionToFailed(SettlementState from)
    {
        var record = MakeRecord("s-002", from);
        SetupRepo(record);
        var svc = BuildSvc();

        var result = await svc.TransitionAsync(record.Id, SettlementState.Failed,
            reason: "test failure", failureCode: "TEST_FAIL");

        result.State.Should().Be(SettlementState.Failed);
    }

    // ── Invalid transitions throw and publish an error event ─────────────────

    [Theory]
    [InlineData(SettlementState.Created,  SettlementState.Settled)]
    [InlineData(SettlementState.Settled,  SettlementState.Routed)]
    [InlineData(SettlementState.Failed,   SettlementState.Executing)]
    [InlineData(SettlementState.Routed,   SettlementState.AwaitingFinality)]
    public async Task InvalidTransition_ThrowsAndPublishesError(SettlementState from, SettlementState to)
    {
        var record = MakeRecord("s-003", from);
        SetupRepo(record);
        var svc = BuildSvc();

        await Assert.ThrowsAsync<InvalidOperationException>(
            () => svc.TransitionAsync(record.Id, to));

        _publisher.Verify(p => p.PublishErrorAsync(
            It.Is<ErrorEvent>(e => e.Component == "Settlement.StateMachine"),
            It.IsAny<string>(),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    // ── Missing record throws KeyNotFoundException ────────────────────────────

    [Fact]
    public async Task MissingRecord_Throws_KeyNotFoundException()
    {
        _repo.Setup(r => r.GetAsync("missing", It.IsAny<CancellationToken>()))
             .ReturnsAsync((SettlementRecord?)null);

        var svc = BuildSvc();

        await Assert.ThrowsAsync<KeyNotFoundException>(
            () => svc.TransitionAsync("missing", SettlementState.Routed));
    }

    // ── Transition appends to audit history ──────────────────────────────────

    [Fact]
    public async Task Transition_AppendsToTransitionHistory()
    {
        var record = MakeRecord("s-004", SettlementState.Created);
        SetupRepo(record);
        var svc = BuildSvc();

        var r1 = await svc.TransitionAsync(record.Id, SettlementState.Routed);

        // Update repo mock to return updated record for next transition
        _repo.Setup(r => r.GetAsync(record.Id, It.IsAny<CancellationToken>()))
             .ReturnsAsync(r1);

        var r2 = await svc.TransitionAsync(record.Id, SettlementState.Reserved);

        r2.Transitions.Should().HaveCountGreaterThanOrEqualTo(1);
    }
}
