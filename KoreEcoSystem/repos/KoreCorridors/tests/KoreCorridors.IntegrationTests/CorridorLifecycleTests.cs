using Xunit;
using KoreCorridors.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreCorridors.IntegrationTests;

public class CorridorLifecycleTests
{
    [Fact]
    public void FullLifecycle_Create_Authorize_Enable_Freeze_Thaw()
    {
        var svc = new CorridorService(NullLogger<CorridorService>.Instance);
        var corridor = svc.Create("INST1", "INST2", "ZA", "US", "ZAR", "USD", "SWIFT");
        Assert.Equal("Created", corridor.Status);

        var auth = svc.Authorize(corridor.CorridorId)!;
        Assert.Equal("Authorized", auth.Status);

        var enabled = svc.Enable(corridor.CorridorId)!;
        Assert.Equal("Active", enabled.Status);

        var frozen = svc.Freeze(corridor.CorridorId, "Maintenance")!;
        Assert.Equal("Frozen", frozen.Status);

        var thawed = svc.Thaw(corridor.CorridorId)!;
        Assert.Equal("Authorized", thawed.Status); // Thaw only unfreezes — does NOT auto-enable
        Assert.False(thawed.IsEnabled);
        Assert.False(thawed.IsFrozen);
        Assert.Null(thawed.FreezeReason);

        // Caller must explicitly re-enable after thaw
        var reEnabled = svc.Enable(corridor.CorridorId)!;
        Assert.Equal("Active", reEnabled.Status);
        Assert.True(reEnabled.IsEnabled);
    }
}
