using Common.Fabric.Services.UnifiedAccount;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Services.UnifiedAccount;
using Microsoft.EntityFrameworkCore;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class LinkedBankAccountStoreTests
{
    [Fact]
    public async Task GetByVaultIdAsync_HydratesFromActiveMatchingNostro()
    {
        await using var db = CreateDatabase();
        db.LinkedBankAccounts.Add(LinkedAccount());
        db.NostroAccounts.Add(Nostro(isActive: true, isReconciled: true));
        await db.SaveChangesAsync();

        var result = await new LinkedBankAccountStore(db)
            .GetByVaultIdAsync("STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203");

        Assert.NotNull(result);
        Assert.Equal(1250.25m, result.AvailableBalance);
        Assert.Equal(10.75m, result.PendingBalance);
        Assert.True(result.IsReconciled);
        Assert.Equal("STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203", result.VaultId);
    }

    [Fact]
    public async Task GetAllByKoreIdAsync_HydratesMatchingNostroWithoutChangingVaultIdentity()
    {
        await using var db = CreateDatabase();
        db.LinkedBankAccounts.Add(LinkedAccount());
        db.NostroAccounts.Add(Nostro(isActive: true, isReconciled: true));
        await db.SaveChangesAsync();

        var results = await new LinkedBankAccountStore(db)
            .GetAllByKoreIdAsync("bryan@korenet.cloud");

        var result = Assert.Single(results);
        Assert.True(result.IsReconciled);
        Assert.Equal(1250.25m, result.AvailableBalance);
        Assert.Equal("STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203", result.VaultId);
    }

    [Fact]
    public async Task GetByVaultIdAsync_DoesNotHydrateFromInactiveNostro()
    {
        await using var db = CreateDatabase();
        db.LinkedBankAccounts.Add(LinkedAccount());
        db.NostroAccounts.Add(Nostro(isActive: false, isReconciled: true));
        await db.SaveChangesAsync();

        var result = await new LinkedBankAccountStore(db)
            .GetByVaultIdAsync("STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203");

        Assert.NotNull(result);
        Assert.Equal(100m, result.AvailableBalance);
        Assert.Equal(5m, result.PendingBalance);
        Assert.False(result.IsReconciled);
    }

    private static FabricDbContext CreateDatabase()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .Options;
        return new FabricDbContext(options);
    }

    private static LinkedBankAccountEntity LinkedAccount() => new()
    {
        Id = "LINK-SBZAZAJJ-BW-MAIDEN",
        VaultId = "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
        KoreId = "bryan@korenet.cloud",
        Role = AccountRole.Treasury.ToString(),
        AccountName = "Bryan Wayne Maiden Standard Bank Treasury",
        BankName = "Standard Bank of South Africa Limited",
        SwiftCode = "SBZAZAJJ",
        AccountNumber = "10277185279",
        Currency = "ZAR",
        Jurisdiction = "ZA",
        AvailableBalance = 100m,
        PendingBalance = 5m,
        IsReconciled = false,
        LinkedAt = DateTime.UtcNow,
        LinkedBy = "bryan@korenet.cloud",
    };

    private static NostroAccountEntity Nostro(bool isActive, bool isReconciled) => new()
    {
        NostroAccountId = "KORE-ENT-F2810EDB-EDD7",
        VaultId = "30082601/01140001-348b-0946-7b07-1259b67e0949",
        BankName = "Standard Bank",
        SwiftCode = "SBZAZAJJ",
        AccountNumber = "10277185279",
        Currency = "ZAR",
        CurrentBalance = 1250.25,
        PendingAmount = 10.75,
        IsActive = isActive,
        IsReconciled = isReconciled,
        UpdatedAt = DateTime.UtcNow,
    };
}