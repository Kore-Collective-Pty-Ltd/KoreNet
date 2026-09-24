namespace KoreNet.Correspondent.Tests;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Infrastructure.Services;
using Xunit;

public sealed class ExecutionGateTests
{
    private readonly ExecutionGateService _gate = new(minCorridorScore: 70, minConnectorScore: 80, minRollingSla: 70);

    [Fact]
    public void Evaluate_AllChecksPassing_ExecutionEnabled()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-001",
            visibility: VisibilityState.AVAILABLE,
            corridorScore: 85,
            connectorScore: 90,
            rollingSla: 80,
            amlPassing: true,
            sanctionsPassing: true,
            regulatoryLock: false);

        Assert.True(state.ExecutionEnabled);
        Assert.Equal(string.Empty, state.DenialReason);
    }

    [Fact]
    public void Evaluate_VisibilityBelowAvailable_ExecutionDenied()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-002",
            visibility: VisibilityState.POSTED,
            corridorScore: 85,
            connectorScore: 90,
            rollingSla: 80,
            amlPassing: true,
            sanctionsPassing: true,
            regulatoryLock: false);

        Assert.False(state.ExecutionEnabled);
        Assert.Contains("VISIBILITY_INSUFFICIENT", state.DenialReason);
    }

    [Fact]
    public void Evaluate_CorridorScoreBelowMin_ExecutionDenied()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-003",
            visibility: VisibilityState.AVAILABLE,
            corridorScore: 60,
            connectorScore: 90,
            rollingSla: 80,
            amlPassing: true,
            sanctionsPassing: true,
            regulatoryLock: false);

        Assert.False(state.ExecutionEnabled);
        Assert.Contains("CORRIDOR_SCORE_BELOW_MIN", state.DenialReason);
    }

    [Fact]
    public void Evaluate_ConnectorScoreBelowMin_ExecutionDenied()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-004",
            visibility: VisibilityState.AVAILABLE,
            corridorScore: 85,
            connectorScore: 70,
            rollingSla: 80,
            amlPassing: true,
            sanctionsPassing: true,
            regulatoryLock: false);

        Assert.False(state.ExecutionEnabled);
        Assert.Contains("CONNECTOR_SCORE_BELOW_MIN", state.DenialReason);
    }

    [Fact]
    public void Evaluate_RollingSlaBelowMin_ExecutionDenied()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-005",
            visibility: VisibilityState.AVAILABLE,
            corridorScore: 85,
            connectorScore: 90,
            rollingSla: 50,
            amlPassing: true,
            sanctionsPassing: true,
            regulatoryLock: false);

        Assert.False(state.ExecutionEnabled);
        Assert.Contains("ROLLING_SLA_BELOW_MIN", state.DenialReason);
    }

    [Fact]
    public void Evaluate_AmlFailing_ExecutionDenied()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-006",
            visibility: VisibilityState.AVAILABLE,
            corridorScore: 85,
            connectorScore: 90,
            rollingSla: 80,
            amlPassing: false,
            sanctionsPassing: true,
            regulatoryLock: false);

        Assert.False(state.ExecutionEnabled);
        Assert.Contains("AML_CHECK_FAILING", state.DenialReason);
    }

    [Fact]
    public void Evaluate_SanctionsFailing_ExecutionDenied()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-007",
            visibility: VisibilityState.AVAILABLE,
            corridorScore: 85,
            connectorScore: 90,
            rollingSla: 80,
            amlPassing: true,
            sanctionsPassing: false,
            regulatoryLock: false);

        Assert.False(state.ExecutionEnabled);
        Assert.Contains("SANCTIONS_CHECK_FAILING", state.DenialReason);
    }

    [Fact]
    public void Evaluate_RegulatoryLockActive_ExecutionDenied()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-008",
            visibility: VisibilityState.AVAILABLE,
            corridorScore: 85,
            connectorScore: 90,
            rollingSla: 80,
            amlPassing: true,
            sanctionsPassing: true,
            regulatoryLock: true);

        Assert.False(state.ExecutionEnabled);
        Assert.Contains("REGULATORY_LOCK_ACTIVE", state.DenialReason);
    }

    [Fact]
    public void Evaluate_MultipleFailures_AllReasonsIncluded()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-009",
            visibility: VisibilityState.NOT_VISIBLE,
            corridorScore: 50,
            connectorScore: 60,
            rollingSla: 40,
            amlPassing: false,
            sanctionsPassing: false,
            regulatoryLock: true);

        Assert.False(state.ExecutionEnabled);
        Assert.Contains("VISIBILITY_INSUFFICIENT", state.DenialReason);
        Assert.Contains("CORRIDOR_SCORE_BELOW_MIN", state.DenialReason);
        Assert.Contains("CONNECTOR_SCORE_BELOW_MIN", state.DenialReason);
        Assert.Contains("ROLLING_SLA_BELOW_MIN", state.DenialReason);
        Assert.Contains("AML_CHECK_FAILING", state.DenialReason);
        Assert.Contains("SANCTIONS_CHECK_FAILING", state.DenialReason);
        Assert.Contains("REGULATORY_LOCK_ACTIVE", state.DenialReason);
    }

    [Fact]
    public void Evaluate_VisibilityExactlyAvailable_ExecutionAllowed()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-010",
            visibility: VisibilityState.AVAILABLE,
            corridorScore: 70,
            connectorScore: 80,
            rollingSla: 70,
            amlPassing: true,
            sanctionsPassing: true,
            regulatoryLock: false);

        Assert.True(state.ExecutionEnabled);
    }

    [Fact]
    public void Evaluate_VisibilityFinal_ExecutionAllowed()
    {
        var state = _gate.Evaluate(
            connectorId: "conn-011",
            visibility: VisibilityState.FINAL,
            corridorScore: 90,
            connectorScore: 95,
            rollingSla: 90,
            amlPassing: true,
            sanctionsPassing: true,
            regulatoryLock: false);

        Assert.True(state.ExecutionEnabled);
    }

    [Fact]
    public void Evaluate_SetsConnectorIdCorrectly()
    {
        var state = _gate.Evaluate(
            connectorId: "my-connector",
            visibility: VisibilityState.AVAILABLE,
            corridorScore: 85,
            connectorScore: 90,
            rollingSla: 80,
            amlPassing: true,
            sanctionsPassing: true,
            regulatoryLock: false);

        Assert.Equal("my-connector", state.ConnectorId);
    }
}
