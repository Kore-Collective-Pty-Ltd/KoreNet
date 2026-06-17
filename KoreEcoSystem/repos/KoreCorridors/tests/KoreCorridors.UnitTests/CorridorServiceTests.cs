using Xunit;
using KoreCorridors.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreCorridors.UnitTests;

public class CorridorServiceTests
{
    private readonly CorridorService _svc = new(NullLogger<CorridorService>.Instance);

    [Fact]
    public void Create_GeneratesCorridorId()
    {
        var c = _svc.Create("INST1", "INST2", "ZA", "US", "ZAR", "USD", "SWIFT");
        Assert.StartsWith("ZA-US-SWIFT-", c.CorridorId);
        Assert.Equal("Created", c.Status);
        Assert.False(c.IsAuthorized);
    }

    [Fact]
    public void Authorize_SetsAuthorizedFlag()
    {
        var c = _svc.Create("INST1", "INST2", "ZA", "US", "ZAR", "USD", "SWIFT");
        var auth = _svc.Authorize(c.CorridorId);
        Assert.NotNull(auth);
        Assert.True(auth!.IsAuthorized);
        Assert.Equal("Authorized", auth.Status);
    }

    [Fact]
    public void Enable_RequiresAuthorization()
    {
        var c = _svc.Create("INST1", "INST2", "ZA", "US", "ZAR", "USD", "SWIFT");
        Assert.Throws<InvalidOperationException>(() => _svc.Enable(c.CorridorId));
    }

    [Fact]
    public void Enable_WorksAfterAuthorization()
    {
        var c = _svc.Create("INST1", "INST2", "ZA", "US", "ZAR", "USD", "SWIFT");
        _svc.Authorize(c.CorridorId);
        var enabled = _svc.Enable(c.CorridorId);
        Assert.NotNull(enabled);
        Assert.True(enabled!.IsEnabled);
        Assert.Equal("Active", enabled.Status);
    }

    [Fact]
    public void Freeze_DisablesCorridor()
    {
        var c = _svc.Create("INST1", "INST2", "ZA", "US", "ZAR", "USD", "SWIFT");
        _svc.Authorize(c.CorridorId);
        _svc.Enable(c.CorridorId);
        var frozen = _svc.Freeze(c.CorridorId, "Drift exceeded threshold");
        Assert.NotNull(frozen);
        Assert.True(frozen!.IsFrozen);
        Assert.False(frozen.IsEnabled);
        Assert.Equal("Drift exceeded threshold", frozen.FreezeReason);
    }

    [Fact]
    public void Thaw_UnfreezesButDoesNotAutoEnable()
    {
        var c = _svc.Create("INST1", "INST2", "ZA", "US", "ZAR", "USD", "SWIFT");
        _svc.Authorize(c.CorridorId);
        _svc.Enable(c.CorridorId);
        _svc.Freeze(c.CorridorId, "test");
        var thawed = _svc.Thaw(c.CorridorId);
        Assert.NotNull(thawed);
        Assert.False(thawed!.IsFrozen);
        Assert.False(thawed.IsEnabled); // Thaw only unfreezes — caller must explicitly Enable()
        Assert.Equal("Authorized", thawed.Status);
        Assert.Null(thawed.FreezeReason);
    }

    [Fact]
    public void UpdateDrift_AutoFreezesOnThreshold()
    {
        var c = _svc.Create("INST1", "INST2", "ZA", "US", "ZAR", "USD", "SWIFT");
        _svc.Authorize(c.CorridorId);
        _svc.Enable(c.CorridorId);
        var updated = _svc.UpdateDrift(c.CorridorId, 0.95m, 5, 5);
        Assert.NotNull(updated);
        Assert.True(updated!.IsFrozen);
        Assert.Equal("AutoFrozen", updated.Status);
    }

    [Fact]
    public void GetActive_FiltersCorrectly()
    {
        var c1 = _svc.Create("INST1", "INST2", "ZA", "US", "ZAR", "USD", "SWIFT");
        _svc.Authorize(c1.CorridorId);
        _svc.Enable(c1.CorridorId);
        var c2 = _svc.Create("INST3", "INST4", "UK", "EU", "GBP", "EUR", "SEPA");
        Assert.Single(_svc.GetActive());
    }
}
