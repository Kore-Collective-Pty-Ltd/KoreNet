using Fabric.Data.Gates;
using System;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// The C# counterpart of tests/test_autonomy_latch.py. These cover the decisions the latch
/// makes on its own — which state permits action, and what an unreadable state means. The
/// transition rules are enforced by a database trigger and are tested on the Python side
/// against a live schema; they are not re-asserted here.
/// </summary>
public class AutonomyLatchTests
{
    private static AutonomyLatch LatchIn(LatchState state) =>
        new(state, DateTime.UtcNow, "test", null);

    [Theory]
    [InlineData(LatchState.Disarmed, false)]
    [InlineData(LatchState.Armed, true)]
    [InlineData(LatchState.Activated, false)]
    public void AutonomyEnabledOnlyWhenArmed(LatchState state, bool expected)
    {
        Assert.Equal(expected, LatchIn(state).AutonomyEnabled);
    }

    [Fact]
    public void ArmedIsTheOnlyStateThatMayAct()
    {
        LatchIn(LatchState.Armed).AssertMayAct("dispatch");

        foreach (var state in new[] { LatchState.Disarmed, LatchState.Activated })
        {
            var halted = Assert.Throws<AutonomyHaltedException>(
                () => LatchIn(state).AssertMayAct("dispatch"));
            Assert.Equal(state, halted.State);
            Assert.Equal("dispatch", halted.Action);
        }
    }

    [Fact]
    public void HaltNamesTheRefusedActionAndTheState()
    {
        var halted = Assert.Throws<AutonomyHaltedException>(
            () => LatchIn(LatchState.Disarmed).AssertMayAct("movement_orchestrator_dispatch"));

        Assert.Contains("movement_orchestrator_dispatch", halted.Message);
        Assert.Contains("DISARMED", halted.Message);
    }

    [Theory]
    [InlineData("DISARMED", LatchState.Disarmed)]
    [InlineData("ARMED", LatchState.Armed)]
    [InlineData("ACTIVATED", LatchState.Activated)]
    public void KnownStatesParseToThemselves(string stored, LatchState expected)
    {
        Assert.Equal(expected, AutonomyLatch.ParseState(stored));
    }

    // The failure that matters: a latch we cannot read must never read as permission.
    // Lower case is included deliberately — the stored value is upper case by CHECK
    // constraint, so anything else is a value we do not recognise.
    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData("armed")]
    [InlineData("ARMED ")]
    [InlineData("UNKNOWN")]
    public void AnUnrecognisedStateIsNotPermission(string? stored)
    {
        var state = AutonomyLatch.ParseState(stored);

        Assert.NotEqual(LatchState.Armed, state);
        Assert.False(LatchIn(state).AutonomyEnabled);
        Assert.Throws<AutonomyHaltedException>(() => LatchIn(state).AssertMayAct("dispatch"));
    }
}
