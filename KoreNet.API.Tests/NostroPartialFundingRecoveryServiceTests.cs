using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Entities;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class NostroPartialFundingRecoveryServiceTests
{
    [Fact]
    public async Task RecoverAsync_CreditsOnlyMissingTargetLeg()
    {
        await using var context = CreateDatabase();
        SeedPartialFunding(context);
        var service = new NostroPartialFundingRecoveryService(context);

        var result = await service.RecoverAsync(CreateRequest(), CancellationToken.None);

        Assert.False(result.AlreadyRecovered);
        Assert.Equal(499_500_000d, result.SourceBalance);
        Assert.Equal(9_500_000d, result.TargetBalance);
        Assert.Equal(499_500_000d, (await context.Vaults.SingleAsync()).Balance);
        Assert.Equal(9_500_000d, (await context.NostroAccounts.SingleAsync()).CurrentBalance);
    }

    [Fact]
    public async Task RecoverAsync_ReplayIsIdempotent()
    {
        await using var context = CreateDatabase();
        SeedPartialFunding(context);
        var service = new NostroPartialFundingRecoveryService(context);

        await service.RecoverAsync(CreateRequest(), CancellationToken.None);
        var replay = await service.RecoverAsync(CreateRequest(), CancellationToken.None);

        Assert.True(replay.AlreadyRecovered);
        Assert.Equal(9_500_000d, replay.TargetBalance);
    }

    [Fact]
    public async Task RecoverAsync_RejectsUnexpectedSourceBalance()
    {
        await using var context = CreateDatabase();
        SeedPartialFunding(context);
        context.Vaults.Single().Balance = 490_000_000d;
        await context.SaveChangesAsync();
        var service = new NostroPartialFundingRecoveryService(context);

        var exception = await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.RecoverAsync(CreateRequest(), CancellationToken.None));

        Assert.Contains("Source balance mismatch", exception.Message);
        Assert.Equal(0d, context.NostroAccounts.Single().CurrentBalance);
    }

    private static FabricDbContext CreateDatabase()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .ConfigureWarnings(warnings => warnings.Ignore(InMemoryEventId.TransactionIgnoredWarning))
            .Options;
        return new FabricDbContext(options);
    }

    private static NostroPartialFundingRecoveryRequest CreateRequest() => new(
        "KORE-VLT-INFINITY-F41C8DB1",
        "KORE-ENT-F2810EDB-EDD7",
        9_500_000d,
        "ZAR",
        "Operational expenses",
        499_500_000d,
        0d);

    private static void SeedPartialFunding(FabricDbContext context)
    {
        context.Vaults.Add(new VaultRecord
        {
            Id = "KORE-VLT-INFINITY-F41C8DB1",
            Balance = 499_500_000d,
            Currency = "ZAR"
        });
        context.NostroAccounts.Add(new NostroAccountEntity
        {
            NostroAccountId = "KORE-ENT-F2810EDB-EDD7",
            VaultId = "30082601/01140001-348b-0946-7b07-1259b67e0949",
            BankName = "Standard Bank",
            SwiftCode = "SBZAZAJJ",
            AccountNumber = "10277185279",
            Currency = "ZAR",
            CurrentBalance = 0d,
            CreatedAt = DateTime.SpecifyKind(new DateTime(2026, 8, 30), DateTimeKind.Unspecified),
            UpdatedAt = DateTime.SpecifyKind(new DateTime(2026, 8, 30), DateTimeKind.Unspecified),
            LastReconciliationDate = DateTime.SpecifyKind(new DateTime(2026, 8, 30), DateTimeKind.Unspecified)
        });
        context.NostroTransactions.Add(new NostroTransactionEntity
        {
            TransactionId = "TX-1",
            PaymentId = "PAY-1",
            UETR = "UETR-1",
            SourceVaultId = "KORE-VLT-INFINITY-F41C8DB1",
            TargetNostroAccountId = "KORE-ENT-F2810EDB-EDD7",
            Amount = 9_500_000d,
            Currency = "ZAR",
            PaymentReference = "Operational expenses",
            PaymentPurpose = "Operational expenses",
            Status = "COMPLETED",
            CreatedAt = DateTime.UtcNow,
            ExecutedAt = DateTime.UtcNow,
            SettlementDate = DateTime.UtcNow,
            SwiftMT103 = string.Empty,
            PACS008Message = string.Empty,
            ComprehensivePdfPath = string.Empty,
            Signers = string.Empty
        });
        context.SaveChanges();
    }
}