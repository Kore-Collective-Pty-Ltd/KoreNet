using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreVaultDAO.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreVaultDAO.Module.Tests;

/// <summary>
/// Verifies the fail-closed contract of <see cref="KoreVaultDAOModuleService"/>:
/// with no on-chain DAO contract configured (DAO_CONTRACT_ADDRESS / DAO:ContractAddress),
/// every state-changing / query op must throw rather than return fabricated DAO data,
/// while the health endpoint stays green.
///
/// All DAO_CONTRACT_ADDRESS env mutation is confined to <see cref="BuildService"/> with
/// a try/finally restore, so it cannot leak into other tests.
/// </summary>
public class KoreVaultDaoFailClosedTests
{
    private const string EnvVar = "DAO_CONTRACT_ADDRESS";

    private static KoreVaultDAOModuleService BuildService(string? contractAddress)
    {
        var previous = Environment.GetEnvironmentVariable(EnvVar);
        Environment.SetEnvironmentVariable(EnvVar, contractAddress);
        try
        {
            var audit = new Mock<IAuditTrail>();
            audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);

            // Mock IConfiguration indexer returns null for DAO:ContractAddress by default,
            // so the env var is the sole source of the contract address.
            return new KoreVaultDAOModuleService(
                NullLogger<KoreVaultDAOModuleService>.Instance,
                audit.Object,
                Mock.Of<IStructuredLogger>(),
                Mock.Of<IConfiguration>());
        }
        finally
        {
            Environment.SetEnvironmentVariable(EnvVar, previous);
        }
    }

    private static CreateDAORequest SampleCreateRequest() => new(
        "Test DAO",
        "unit-test",
        DAOType.Investment,
        new GovernanceConfig(51m, 50m, TimeSpan.FromDays(7), TimeSpan.FromDays(1), true),
        Array.Empty<string>());

    [Fact]
    public async Task CreateDAO_FailsClosed_WhenNoContractConfigured()
    {
        var svc = BuildService(contractAddress: null);
        await Assert.ThrowsAsync<InvalidOperationException>(() => svc.CreateDAOAsync(SampleCreateRequest()));
    }

    [Fact]
    public async Task GetDAO_FailsClosed_WhenNoContractConfigured()
    {
        var svc = BuildService(contractAddress: null);
        await Assert.ThrowsAsync<InvalidOperationException>(() => svc.GetDAOAsync("DAO-1"));
    }

    [Fact]
    public async Task Vote_FailsClosed_WhenNoContractConfigured()
    {
        var svc = BuildService(contractAddress: null);
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => svc.VoteAsync("DAO-1", "PROP-1", new VoteRequest("MEMBER-1", VoteChoice.For)));
    }

    [Fact]
    public async Task Deposit_FailsClosed_WhenNoContractConfigured()
    {
        var svc = BuildService(contractAddress: null);
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => svc.DepositAsync("DAO-1", new DepositRequest("USDC", 100m, "0xabc")));
    }

    [Fact]
    public async Task Withdraw_FailsClosed_WhenNoContractConfigured()
    {
        var svc = BuildService(contractAddress: null);
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => svc.WithdrawAsync("DAO-1", new WithdrawRequest("USDC", 100m, "0xdef", "PROP-1")));
    }

    [Fact]
    public async Task TokenizeAsset_FailsClosed_WhenNoContractConfigured()
    {
        var svc = BuildService(contractAddress: null);
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => svc.TokenizeAssetAsync("DAO-1", new TokenizeAssetRequest("Gold", "commodity", 1000m, "GLD")));
    }

    [Fact]
    public async Task Health_StaysGreen_EvenWhenNoContractConfigured()
    {
        var svc = BuildService(contractAddress: null);
        var health = await svc.GetHealthAsync();
        Assert.True(health.IsHealthy);
    }

    [Fact]
    public async Task CreateDAO_Succeeds_WhenContractConfigured()
    {
        var svc = BuildService(contractAddress: "0x00000000000000000000000000000000000000a1");
        var dao = await svc.CreateDAOAsync(SampleCreateRequest());
        Assert.NotNull(dao);
        Assert.False(string.IsNullOrEmpty(dao.DAOId));
        Assert.NotEqual("pending", dao.DAOId); // no fabricated "pending" fallback
        Assert.StartsWith("DAO-", dao.DAOId);
    }
}
