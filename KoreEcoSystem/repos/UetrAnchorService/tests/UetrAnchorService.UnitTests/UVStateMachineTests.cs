using Xunit;
using UetrAnchorService.Core.Models;
using UetrAnchorService.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace UetrAnchorService.UnitTests;

public class UVStateMachineTests
{
    private readonly UVStateMachine _sm = new(NullLogger<UVStateMachine>.Instance);

    private static UetrRecord CreateRecord(UVState state = UVState.NOT_VISIBLE) => new()
    {
        Uetr = "test-uetr", CorridorId = "ZAR-USD", RailId = "SWIFT", RailStatus = "Active",
        CurrentState = state
    };

    [Fact]
    public void Transition_ValidProgression_Succeeds()
    {
        var record = CreateRecord();
        var result = _sm.Transition(record, UVState.VISIBLE, "rail-ack-evidence", "audit-001");
        Assert.Equal(UVState.VISIBLE, result.CurrentState);
    }

    [Fact]
    public void Transition_InvalidSkip_Throws()
    {
        var record = CreateRecord();
        Assert.Throws<InvalidOperationException>(() =>
            _sm.Transition(record, UVState.SETTLED, "evidence", "audit-001"));
    }

    [Fact]
    public void Transition_NoEvidence_Throws()
    {
        var record = CreateRecord();
        Assert.Throws<InvalidOperationException>(() =>
            _sm.Transition(record, UVState.VISIBLE, "", "audit-001"));
    }

    [Fact]
    public void Transition_NoAuditEventId_Throws()
    {
        var record = CreateRecord();
        Assert.Throws<InvalidOperationException>(() =>
            _sm.Transition(record, UVState.VISIBLE, "evidence", ""));
    }

    [Fact]
    public void Transition_FullLifecycle()
    {
        var record = CreateRecord();
        record = _sm.Transition(record, UVState.VISIBLE, "rail-ack", "a1");
        record = _sm.Transition(record, UVState.DEPENDABLE, "core-posting", "a2");
        record = _sm.Transition(record, UVState.AVAILABLE, "gl-parity", "a3");
        record = _sm.Transition(record, UVState.SPENDABLE, "nostro-confirmed", "a4");
        record = _sm.Transition(record, UVState.SETTLED, "settlement-proof", "a5");
        record = _sm.Transition(record, UVState.AUDITED, "audit-anchor", "a6");
        record = _sm.Transition(record, UVState.ARCHIVED, "archive-proof", "a7");
        Assert.Equal(UVState.ARCHIVED, record.CurrentState);
        Assert.Equal(7, record.TransitionHistory.Count);
    }

    [Fact]
    public void Transition_Archived_CannotProgress()
    {
        var record = CreateRecord(UVState.ARCHIVED);
        Assert.Throws<InvalidOperationException>(() =>
            _sm.Transition(record, UVState.NOT_VISIBLE, "evidence", "audit"));
    }
}
