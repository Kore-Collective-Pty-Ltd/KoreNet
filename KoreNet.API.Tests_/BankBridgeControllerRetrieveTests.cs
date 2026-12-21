using System;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using global::Common.Fabric.Services;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public class BankBridgeControllerRetrieveTests
{
    private static FabricDbContext CreateDatabase()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .Options;
        return new FabricDbContext(options);
    }

    private static BankBridgeController CreateController(FabricDbContext db)
    {
        return new BankBridgeController(
            db,
            NullLogger<BankBridgeController>.Instance,
            new Mock<IUniversalLickService>().Object,
            new Mock<IUniversalVisibilityService>().Object,
            null!,
            new Mock<IKoreIdService>().Object);
    }

    private static SettlementTransactionEntity VerifiedSettlement(string uetr, string paymentId) => new()
    {
        Id = Guid.NewGuid(),
        PaymentId = paymentId,
        Uetr = uetr,
        Status = "SETTLED",
        GlPosted = true,
        SettlementReference = "SETREF-REAL-001",
        Amount = 12345.67m,
        Currency = "ZAR",
        CustomerName = "Real Beneficiary Ltd",
        AccountNumber = "9988776655",
        BankSwift = "FIRNZAJJ",
        CreatedAt = DateTime.UtcNow.AddDays(-1),
        SettledAt = DateTime.UtcNow,
    };

    [Fact]
    public void RetrieveMt103_NoMatchingSettlement_ReturnsNotFound_NoDocumentFabricated()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveMt103(new BankBridgeDocumentRequest
        {
            Uetr = "UETR-DOES-NOT-EXIST",
            KoreId = "KORE-DOES-NOT-EXIST",
            Amount = "999999999.00",
            BeneficiaryName = "Attacker Controlled Name",
        });

        var notFound = Assert.IsType<NotFoundObjectResult>(result);
        var body = Assert.IsAssignableFrom<object>(notFound.Value);
        var errorProp = body.GetType().GetProperty("error")?.GetValue(body);
        Assert.Equal("SETTLEMENT_NOT_VERIFIED", errorProp);
    }

    [Fact]
    public void RetrieveMt103_SettlementNotGlPosted_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var settlement = VerifiedSettlement("UETR-UNPOSTED", "KORE-UNPOSTED");
        settlement.GlPosted = false;
        db.SettlementTransactions.Add(settlement);
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.RetrieveMt103(new BankBridgeDocumentRequest { Uetr = "UETR-UNPOSTED" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveMt103_VerifiedSettlement_ReturnsRealValues_NotCallerClaimedValues()
    {
        using var db = CreateDatabase();
        db.SettlementTransactions.Add(VerifiedSettlement("UETR-REAL-001", "KORE-REAL-001"));
        db.SaveChanges();
        var controller = CreateController(db);

        // Caller claims a wildly different amount/beneficiary than what's actually settled.
        var result = controller.RetrieveMt103(new BankBridgeDocumentRequest
        {
            Uetr = "UETR-REAL-001",
            Amount = "1.00",
            BeneficiaryName = "Attacker Controlled Name",
            BeneficiaryAccount = "0000000000",
        });

        var ok = Assert.IsType<OkObjectResult>(result);
        var body = ok.Value!;
        var type = body.GetType();
        Assert.Equal(12345.67m, type.GetProperty("amount")!.GetValue(body));
        Assert.Equal("Real Beneficiary Ltd", type.GetProperty("beneficiaryName")!.GetValue(body));
        Assert.Equal("9988776655", type.GetProperty("beneficiaryAccount")!.GetValue(body));
        Assert.Equal("SETTLED", type.GetProperty("status")!.GetValue(body));
        Assert.Equal("SETREF-REAL-001", type.GetProperty("swiftReference")!.GetValue(body));
    }

    [Fact]
    public void RetrievePop_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrievePop(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrievePop_NullRequest_ReturnsNotFound_InsteadOfFabricatingFromDefaults()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrievePop(null);

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveSettlementConfirmation_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveSettlementConfirmation(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveSettlementConfirmation_VerifiedSettlement_ReturnsRealAmountAndStatus()
    {
        using var db = CreateDatabase();
        db.SettlementTransactions.Add(VerifiedSettlement("UETR-REAL-002", "KORE-REAL-002"));
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.RetrieveSettlementConfirmation(new BankBridgeDocumentRequest
        {
            Uetr = "UETR-REAL-002",
            Amount = "1.00",
        });

        var ok = Assert.IsType<OkObjectResult>(result);
        var body = ok.Value!;
        var type = body.GetType();
        Assert.Equal(12345.67m, type.GetProperty("amount")!.GetValue(body));
        Assert.Equal("SETTLED", type.GetProperty("status")!.GetValue(body));
    }
}
