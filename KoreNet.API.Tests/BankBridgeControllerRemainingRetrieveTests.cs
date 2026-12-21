using System;
using System.Threading.Tasks;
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

/// <summary>
/// Covers the remaining BankBridgeController endpoints fixed to require a verified
/// settlement (or fail closed with an explicit "not wired" status) instead of
/// fabricating document contents from caller-supplied request fields.
/// </summary>
public class BankBridgeControllerRemainingRetrieveTests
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
        SettlementReference = "SETREF-REAL-900",
        Amount = 54321.99m,
        Currency = "ZAR",
        CustomerName = "Real Beneficiary Ltd",
        AccountNumber = "9988776655",
        BankSwift = "FIRNZAJJ",
        CreatedAt = DateTime.UtcNow.AddDays(-1),
        SettledAt = DateTime.UtcNow,
    };

    // ---- MT900 (sender-side only) ----

    [Fact]
    public void RetrieveMt900_ReceiverSide_ReturnsBadRequest_RedirectsToMt910()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveMt900(new BankBridgeDocumentRequest { Uetr = "UETR-X", BankSide = "receiver" });

        var bad = Assert.IsType<BadRequestObjectResult>(result);
        var error = bad.Value!.GetType().GetProperty("error")!.GetValue(bad.Value);
        Assert.Equal("mt900_not_applicable_on_beneficiary_bank", error);
    }

    [Fact]
    public void RetrieveMt900_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveMt900(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING", BankSide = "sender" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveMt900_VerifiedSettlement_UsesRealDebitAmount_NotCallerClaimed()
    {
        using var db = CreateDatabase();
        db.SettlementTransactions.Add(VerifiedSettlement("UETR-900", "KORE-900"));
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.RetrieveMt900(new BankBridgeDocumentRequest
        {
            Uetr = "UETR-900",
            BankSide = "sender",
            Amount = "1.00",
        });

        var ok = Assert.IsType<OkObjectResult>(result);
        var type = ok.Value!.GetType();
        Assert.Equal(54321.99m, type.GetProperty("debitAmount")!.GetValue(ok.Value));
        Assert.Equal("0.00", type.GetProperty("creditAmount")!.GetValue(ok.Value));
    }

    // ---- MT910 (receiver-side only) ----

    [Fact]
    public void RetrieveMt910_SenderSide_ReturnsBadRequest_RedirectsToMt900()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveMt910(new BankBridgeDocumentRequest { Uetr = "UETR-X", BankSide = "sender" });

        var bad = Assert.IsType<BadRequestObjectResult>(result);
        var error = bad.Value!.GetType().GetProperty("error")!.GetValue(bad.Value);
        Assert.Equal("mt910_not_applicable_on_ordering_bank", error);
    }

    [Fact]
    public void RetrieveMt910_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveMt910(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING", BankSide = "receiver" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveMt910_VerifiedSettlement_UsesRealCreditAmount_NotCallerClaimed()
    {
        using var db = CreateDatabase();
        db.SettlementTransactions.Add(VerifiedSettlement("UETR-910", "KORE-910"));
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.RetrieveMt910(new BankBridgeDocumentRequest
        {
            Uetr = "UETR-910",
            BankSide = "receiver",
            Amount = "1.00",
        });

        var ok = Assert.IsType<OkObjectResult>(result);
        var type = ok.Value!.GetType();
        Assert.Equal(54321.99m, type.GetProperty("creditAmount")!.GetValue(ok.Value));
        Assert.Equal("0.00", type.GetProperty("debitAmount")!.GetValue(ok.Value));
    }

    // ---- MT950 ----

    [Fact]
    public void RetrieveMt950_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveMt950(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveMt950_VerifiedSettlement_UsesRealAccountName_NotCallerClaimed()
    {
        using var db = CreateDatabase();
        db.SettlementTransactions.Add(VerifiedSettlement("UETR-950", "KORE-950"));
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.RetrieveMt950(new BankBridgeDocumentRequest
        {
            Uetr = "UETR-950",
            BeneficiaryName = "Attacker Controlled Name",
        });

        var ok = Assert.IsType<OkObjectResult>(result);
        var type = ok.Value!.GetType();
        Assert.Equal("Real Beneficiary Ltd", type.GetProperty("accountName")!.GetValue(ok.Value));
        Assert.Equal("9988776655", type.GetProperty("accountNumber")!.GetValue(ok.Value));
    }

    // ---- Deposit Slip / SWIFT Screen ----

    [Fact]
    public void RetrieveDepositSlip_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveDepositSlip(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveDepositSlip_VerifiedSettlement_UsesRealAccountName()
    {
        using var db = CreateDatabase();
        db.SettlementTransactions.Add(VerifiedSettlement("UETR-DEP", "KORE-DEP"));
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.RetrieveDepositSlip(new BankBridgeDocumentRequest { Uetr = "UETR-DEP" });

        var ok = Assert.IsType<OkObjectResult>(result);
        var type = ok.Value!.GetType();
        Assert.Equal("Real Beneficiary Ltd", type.GetProperty("accountName")!.GetValue(ok.Value));
        Assert.Equal(54321.99m, type.GetProperty("amount")!.GetValue(ok.Value));
    }

    [Fact]
    public void RetrieveSwiftScreen_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveSwiftScreen(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveSwiftScreen_VerifiedSettlement_UsesRealBeneficiaryName()
    {
        using var db = CreateDatabase();
        db.SettlementTransactions.Add(VerifiedSettlement("UETR-SWS", "KORE-SWS"));
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.RetrieveSwiftScreen(new BankBridgeDocumentRequest
        {
            Uetr = "UETR-SWS",
            BeneficiaryName = "Attacker Controlled Name",
        });

        var ok = Assert.IsType<OkObjectResult>(result);
        var type = ok.Value!.GetType();
        Assert.Equal("Real Beneficiary Ltd", type.GetProperty("beneficiaryName")!.GetValue(ok.Value));
    }

    // ---- Payroll MT910 / MT950 ----

    [Fact]
    public void RetrievePayrollMt910_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrievePayrollMt910(new PayrollBankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrievePayrollMt910_VerifiedSettlement_UsesRealCreditAmount()
    {
        using var db = CreateDatabase();
        db.SettlementTransactions.Add(VerifiedSettlement("UETR-PAY910", "KORE-PAY910"));
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.RetrievePayrollMt910(new PayrollBankBridgeDocumentRequest
        {
            Uetr = "UETR-PAY910",
            Amount = "1.00",
        });

        var ok = Assert.IsType<OkObjectResult>(result);
        var type = ok.Value!.GetType();
        Assert.Equal(54321.99m, type.GetProperty("creditAmount")!.GetValue(ok.Value));
        Assert.Equal("Real Beneficiary Ltd", type.GetProperty("beneficiaryName")!.GetValue(ok.Value));
    }

    [Fact]
    public void RetrievePayrollMt950_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrievePayrollMt950(new PayrollBankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    // ---- Statement Extract / Transfer Slip / Bank Slip / Ack Reply (fail-closed) ----

    [Fact]
    public void RetrieveStatementExtract_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveStatementExtract(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveTransferSlip_NullRequest_ReturnsNotFound_InsteadOfFabricatingFromDefaults()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveTransferSlip(null);

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveBankSlip_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveBankSlip(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void RetrieveAckReply_NoMatchingSettlement_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.RetrieveAckReply(new BankBridgeDocumentRequest { Uetr = "UETR-MISSING" });

        Assert.IsType<NotFoundObjectResult>(result);
    }

    // ---- NotifyBank / VerifyAccount / ForcePosting (no real backing service — must fail closed) ----

    [Fact]
    public async Task NotifyBank_AlwaysFailsClosed_NeverClaimsNotificationSent()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = await controller.NotifyBank(new BankNotificationRequest { TransactionId = "TXN-1" });

        var status = Assert.IsType<ObjectResult>(result);
        Assert.Equal(501, status.StatusCode);
        var error = status.Value!.GetType().GetProperty("error")!.GetValue(status.Value);
        Assert.Equal("NOTIFICATION_CHANNEL_NOT_WIRED", error);
    }

    [Fact]
    public void VerifyAccount_AlwaysFailsClosed_NeverClaimsVerified()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.VerifyAccount(new AccountVerificationRequest { AccountNumber = "123", BankCode = "ABC" });

        var status = Assert.IsType<ObjectResult>(result);
        Assert.Equal(501, status.StatusCode);
        var error = status.Value!.GetType().GetProperty("error")!.GetValue(status.Value);
        Assert.Equal("ACCOUNT_VERIFICATION_NOT_WIRED", error);
    }

    [Fact]
    public void ForcePosting_AlwaysFailsClosed_NeverClaimsGlPosted()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.ForcePosting(new ForcePostingRequest { TransactionId = "TXN-1" });

        var status = Assert.IsType<ObjectResult>(result);
        Assert.Equal(501, status.StatusCode);
        var error = status.Value!.GetType().GetProperty("error")!.GetValue(status.Value);
        Assert.Equal("GL_POSTING_NOT_WIRED", error);
    }

    // ---- GetVisibility ----

    [Fact]
    public void GetVisibility_UnknownTransactionId_ReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = controller.GetVisibility("does-not-exist");

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public void GetVisibility_SettledAndGlPosted_ReturnsSpendable()
    {
        using var db = CreateDatabase();
        db.SettlementTransactions.Add(VerifiedSettlement("UETR-VIS-1", "KORE-VIS-1"));
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.GetVisibility("UETR-VIS-1");

        var ok = Assert.IsType<OkObjectResult>(result);
        var type = ok.Value!.GetType();
        Assert.Equal("SPENDABLE", type.GetProperty("apoState")!.GetValue(ok.Value));
    }

    [Fact]
    public void GetVisibility_GlPostedButNotSettled_ReturnsAvailable_NotSpendable()
    {
        using var db = CreateDatabase();
        var settlement = VerifiedSettlement("UETR-VIS-2", "KORE-VIS-2");
        settlement.Status = "PENDING";
        db.SettlementTransactions.Add(settlement);
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.GetVisibility("UETR-VIS-2");

        var ok = Assert.IsType<OkObjectResult>(result);
        var type = ok.Value!.GetType();
        Assert.Equal("AVAILABLE", type.GetProperty("apoState")!.GetValue(ok.Value));
    }

    [Fact]
    public void GetVisibility_NotGlPosted_ReturnsDependable_NotSpendableOrAvailable()
    {
        using var db = CreateDatabase();
        var settlement = VerifiedSettlement("UETR-VIS-3", "KORE-VIS-3");
        settlement.GlPosted = false;
        db.SettlementTransactions.Add(settlement);
        db.SaveChanges();
        var controller = CreateController(db);

        var result = controller.GetVisibility("UETR-VIS-3");

        var ok = Assert.IsType<OkObjectResult>(result);
        var type = ok.Value!.GetType();
        Assert.Equal("DEPENDABLE", type.GetProperty("apoState")!.GetValue(ok.Value));
    }
}
