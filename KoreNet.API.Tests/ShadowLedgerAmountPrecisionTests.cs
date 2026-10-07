using System;
using System.Linq;
using System.Net.Http;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class ShadowLedgerAmountPrecisionTests
{
    // settlement_transactions.amount is decimal(18,2). Eighteen significant digits exceed
    // what a double can represent, so routing an amount through one truncates real money.
    // This value is the regression: it survives decimal and does not survive double.
    private const decimal ExactAmount = 1234567890123456.78m;

    [Fact]
    public async Task SeedShadowLedger_StoresSettlementAmountWithoutFloatingPointLoss()
    {
        Assert.NotEqual(ExactAmount, (decimal)(double)ExactAmount);

        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N")).Options;
        await using var database = new FabricDbContext(options);
        database.SettlementTransactions.Add(new SettlementTransactionEntity
        {
            Id = Guid.NewGuid(),
            PaymentId = "PAY-PRECISION-1",
            Status = "SETTLED",
            GlPosted = true,
            Amount = ExactAmount,
            Currency = "ZAR",
            VaultId = "vault-precision"
        });
        await database.SaveChangesAsync();

        var audit = new Mock<global::Common.Fabric.Audit.IAuditTrail>(MockBehavior.Strict);
        audit.Setup(trail => trail.LogAsync("UniversalLedgerBridge.ShadowSeeded", It.IsAny<object>()))
            .Returns(Task.CompletedTask);

        var service = new UniversalBlockchainLedgerBridgeService(
            database,
            new Mock<global::Common.Fabric.KoreChain.IKoreChainClient>(MockBehavior.Strict).Object,
            new Mock<global::Common.Fabric.Services.IBlockchainOrchestrator>(MockBehavior.Strict).Object,
            new Mock<global::Common.Fabric.Messaging.IMessageBus>(MockBehavior.Strict).Object,
            audit.Object,
            new Mock<global::Common.Fabric.Services.IUniversalLickService>(MockBehavior.Strict).Object,
            new Mock<IHttpClientFactory>(MockBehavior.Strict).Object,
            new ConfigurationBuilder().AddInMemoryCollection().Build(),
            new HttpContextAccessor(),
            NullLogger<UniversalBlockchainLedgerBridgeService>.Instance,
            new Mock<global::Common.Fabric.Services.IKoreIdService>(MockBehavior.Strict).Object);

        var result = await service.SeedShadowLedgerAsync(new UniversalLedgerBridgeRequest
        {
            KoreId = "kore-precision",
            PaymentId = "PAY-PRECISION-1",
            CorrelationId = "precision-guard"
        });

        Assert.True(result.Success);

        await using var verification = new FabricDbContext(options);
        var saved = Assert.Single(await verification.ShadowLedgerEntries.AsNoTracking().ToListAsync());
        Assert.Equal(ExactAmount, saved.Amount);
        Assert.Equal(ExactAmount, saved.BalanceAfter);
    }
}
