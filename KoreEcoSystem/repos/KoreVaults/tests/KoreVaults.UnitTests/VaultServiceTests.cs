using Xunit;
using KoreVaults.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreVaults.UnitTests;

public class VaultServiceTests
{
    private readonly VaultService _svc = new(NullLogger<VaultService>.Instance);

    [Fact]
    public void CreateVault_ReturnsVaultWithId()
    {
        var vault = _svc.CreateVault("INST1", "ZAR", "Nostro");
        Assert.StartsWith("V-", vault.VaultId);
        Assert.Equal("Active", vault.Status);
        Assert.Equal(0m, vault.Balance);
    }

    [Fact]
    public void PairVaults_LinksVaults()
    {
        var v1 = _svc.CreateVault("INST1", "ZAR", "Nostro");
        var v2 = _svc.CreateVault("INST1", "ZAR", "Mirror");
        var paired = _svc.PairVaults(v1.VaultId, v2.VaultId);
        Assert.NotNull(paired);
        Assert.Equal(v2.VaultId, paired!.PairedVaultId);
    }

    [Fact]
    public void UpdateBalance_SetsNewBalance()
    {
        var v = _svc.CreateVault("INST1", "USD", "Nostro");
        var updated = _svc.UpdateBalance(v.VaultId, 50000m);
        Assert.Equal(50000m, updated!.Balance);
    }

    [Fact]
    public void ReserveBalance_ReducesAvailable()
    {
        var v = _svc.CreateVault("INST1", "USD", "Nostro");
        _svc.UpdateBalance(v.VaultId, 10000m);
        var reserved = _svc.ReserveBalance(v.VaultId, 3000m);
        Assert.Equal(7000m, reserved!.AvailableBalance);
    }

    [Fact]
    public void ReserveBalance_ThrowsOnInsufficient()
    {
        var v = _svc.CreateVault("INST1", "USD", "Nostro");
        _svc.UpdateBalance(v.VaultId, 1000m);
        Assert.Throws<InvalidOperationException>(() => _svc.ReserveBalance(v.VaultId, 5000m));
    }

    [Fact]
    public void CheckParity_DetectsDrift()
    {
        var v1 = _svc.CreateVault("INST1", "ZAR", "Nostro");
        var v2 = _svc.CreateVault("INST1", "ZAR", "Mirror");
        _svc.PairVaults(v1.VaultId, v2.VaultId);
        _svc.UpdateBalance(v1.VaultId, 50000m);
        _svc.UpdateBalance(v2.VaultId, 49000m);
        var parity = _svc.CheckParity(v1.VaultId);
        Assert.False(parity.InParity);
        Assert.Equal(1000m, parity.Drift);
        Assert.Equal("Warning", parity.Severity);
    }

    [Fact]
    public void GetHierarchy_ReturnsChildVaults()
    {
        var parent = _svc.CreateVault("INST1", "USD", "Root");
        _svc.CreateVault("INST1", "USD", "Sub", parent.VaultId);
        _svc.CreateVault("INST1", "USD", "Sub", parent.VaultId);
        var hierarchy = _svc.GetHierarchy(parent.VaultId);
        Assert.NotNull(hierarchy);
        Assert.Equal(3, hierarchy!.Children.Count); // parent + 2 children
    }

    [Fact]
    public void CreatePool_CalculatesTotalLiquidity()
    {
        var v1 = _svc.CreateVault("INST1", "EUR", "Nostro");
        var v2 = _svc.CreateVault("INST2", "EUR", "Nostro");
        _svc.UpdateBalance(v1.VaultId, 100000m);
        _svc.UpdateBalance(v2.VaultId, 200000m);
        var pool = _svc.CreatePool("EUR", new[] { v1.VaultId, v2.VaultId });
        Assert.Equal(300000m, pool.TotalLiquidity);
        Assert.StartsWith("LP-", pool.PoolId);
    }
}
