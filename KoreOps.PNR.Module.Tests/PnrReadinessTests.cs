using KoreOps.PNR.Module.Services;
using Xunit;

namespace KoreOps.PNR.Module.Tests;

public sealed class PnrReadinessTests
{
    [Fact]
    public void Missing_store_is_not_ready()
    {
        var result = PnrReadiness.Check(null);

        Assert.False(result.Ready);
    }

    [Fact]
    public void Disarmed_store_is_ready()
    {
        var result = PnrReadiness.Check(new PnrGoLiveStateStore());

        Assert.True(result.Ready);
    }

    [Fact]
    public void Armed_store_is_ready_and_result_does_not_expose_state()
    {
        var store = new PnrGoLiveStateStore();
        store.ArmGoLive("test-operator", Guid.NewGuid());

        var result = PnrReadiness.Check(store);

        Assert.True(result.Ready);
        Assert.Equal("ready", result.Reason);
    }

    [Fact]
    public void Kill_switch_armed_store_is_still_ready()
    {
        var store = new PnrGoLiveStateStore();
        store.ArmKillSwitch("test");

        Assert.True(PnrReadiness.Check(store).Ready);
    }

    [Fact]
    public void Unreadable_store_is_not_ready_and_hides_the_exception()
    {
        var result = PnrReadiness.Check(new ThrowingStore());

        Assert.False(result.Ready);
        Assert.DoesNotContain("boom", result.Reason);
    }

    private sealed class ThrowingStore : IPnrGoLiveStateStore
    {
        public bool IsGoLiveArmed => throw new InvalidOperationException("boom");
        public bool IsKillSwitchArmed => false;
        public DateTime? GoLiveArmedAtUtc => null;
        public string? GoLiveArmedBy => null;
        public DateTime? KillSwitchArmedAtUtc => null;

        public void ArmGoLive(string armedBy, Guid correlationId) { }
        public void RevokeGoLive(string revokedBy) { }
        public void ArmKillSwitch(string reason) { }
        public void RevokeKillSwitch(string revokedBy) { }
    }
}
