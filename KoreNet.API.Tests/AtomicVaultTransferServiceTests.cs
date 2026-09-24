using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class AtomicVaultTransferServiceTests
{
    [Fact]
    public async Task TransferAsync_MovesBothLegsAndJournalsTransfer()
    {
        await using var context = CreateDatabase();
        SeedVaults(context);
        var service = new AtomicVaultTransferService(context);

        var result = await service.TransferAsync(CreateRequest(), "operator-1", CancellationToken.None);

        Assert.False(result.AlreadyCompleted);
        Assert.Equal(97_000_000_000d, result.SourceBalance);
        Assert.Equal(3_004_000_000d, result.DestinationBalance);
        var journal = await context.TreasuryTransfers.SingleAsync();
        Assert.Equal(TransferStatus.Completed, journal.Status);
        Assert.Equal("INTERNAL_VAULT_HYDRATION", journal.TransferType);
    }

    [Fact]
    public async Task TransferAsync_ReplayIsIdempotent()
    {
        await using var context = CreateDatabase();
        SeedVaults(context);
        var service = new AtomicVaultTransferService(context);

        await service.TransferAsync(CreateRequest(), "operator-1", CancellationToken.None);
        var replay = await service.TransferAsync(CreateRequest(), "operator-1", CancellationToken.None);

        Assert.True(replay.AlreadyCompleted);
        Assert.Equal(97_000_000_000d, replay.SourceBalance);
        Assert.Equal(3_004_000_000d, replay.DestinationBalance);
        Assert.Single(context.TreasuryTransfers);
    }

    [Fact]
    public async Task TransferAsync_RejectsBalanceDriftWithoutMutation()
    {
        await using var context = CreateDatabase();
        SeedVaults(context);
        context.Vaults.Single(vault => vault.Id == "KV-MASTER-ZAR-TREASURY").Balance = 99_000_000_000d;
        await context.SaveChangesAsync();
        var service = new AtomicVaultTransferService(context);

        var exception = await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.TransferAsync(CreateRequest(), "operator-1", CancellationToken.None));

        Assert.Contains("Source balance mismatch", exception.Message);
        Assert.Equal(4_000_000d, context.Vaults.Single(vault => vault.Id == "KORE-VLT-INFINITY-F41C8DB1").Balance);
        Assert.Empty(context.TreasuryTransfers);
    }

    [Fact]
    public async Task TransferAsync_RejectsPerTransactionLimit()
    {
        await using var context = CreateDatabase();
        SeedVaults(context);
        context.Vaults.Single(vault => vault.Id == "KV-MASTER-ZAR-TREASURY").PerTxLimit = 2_000_000_000d;
        await context.SaveChangesAsync();
        var service = new AtomicVaultTransferService(context);

        var exception = await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.TransferAsync(CreateRequest(), "operator-1", CancellationToken.None));

        Assert.Contains("per-transaction limit", exception.Message);
        Assert.Empty(context.TreasuryTransfers);
    }

    private static FabricDbContext CreateDatabase()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .ConfigureWarnings(warnings => warnings.Ignore(InMemoryEventId.TransactionIgnoredWarning))
            .Options;
        return new FabricDbContext(options);
    }

    private static AtomicVaultTransferRequest CreateRequest() => new(
        "HYDRATE-INFINITY-20260830-3B",
        "KV-MASTER-ZAR-TREASURY",
        "KORE-VLT-INFINITY-F41C8DB1",
        3_000_000_000m,
        "ZAR",
        "Treasury hydration",
        100_000_000_000d,
        4_000_000d);

    private static void SeedVaults(FabricDbContext context)
    {
        context.Vaults.AddRange(
            new VaultRecord
            {
                Id = "KV-MASTER-ZAR-TREASURY",
                VaultName = "KoreVault Master ZAR Treasury",
                Balance = 100_000_000_000d,
                Currency = "ZAR",
                IsLocked = false,
                WeeklyLimit = 50_000_000_000d,
                DailyLimit = 10_000_000_000d,
                PerTxLimit = 4_000_000_000d
            },
            new VaultRecord
            {
                Id = "KORE-VLT-INFINITY-F41C8DB1",
                VaultName = "Infinity Source Vault",
                Balance = 4_000_000d,
                Currency = "ZAR",
                IsLocked = false
            });
        context.SaveChanges();
    }
}