using Xunit;
using KoreVaults.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreVaults.IntegrationTests;

public class VaultParityTests
{
    [Fact]
    public void FullVaultLifecycle_Create_Fund_Pair_CheckParity()
    {
        var svc = new VaultService(NullLogger<VaultService>.Instance);
        var nostro = svc.CreateVault("INST1", "ZAR", "Nostro");
        var mirror = svc.CreateVault("INST1", "ZAR", "Mirror");
        svc.PairVaults(nostro.VaultId, mirror.VaultId);
        svc.UpdateBalance(nostro.VaultId, 1_000_000m);
        svc.UpdateBalance(mirror.VaultId, 1_000_000m);
        var result = svc.CheckParity(nostro.VaultId);
        Assert.True(result.InParity);
        Assert.Equal("Healthy", result.Severity);
    }
}
