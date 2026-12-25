using System.Reflection;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Authorization;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class EscrowControllerReadEndpointTests
{
    [Theory]
    [InlineData(nameof(EscrowController.GetEscrow))]
    [InlineData(nameof(EscrowController.GetStats))]
    [InlineData(nameof(EscrowController.GetAuditTrail))]
    [InlineData(nameof(EscrowController.GetSettlementPreview))]
    public void ReadOnlyEndpointsUseEscrowReadPolicy(string methodName)
    {
        var method = typeof(EscrowController).GetMethod(methodName)!;
        var authorize = method.GetCustomAttributes<AuthorizeAttribute>().ToArray();

        Assert.Contains(authorize, attribute => attribute.Policy == NostroAuthorization.EscrowReadPolicy);
    }

    [Theory]
    [InlineData(nameof(EscrowStatusController.GetSettlementStatus))]
    [InlineData(nameof(EscrowStatusController.GetAllSettlementStatuses))]
    [InlineData(nameof(EscrowStatusController.GetSignOffQueue))]
    public void EscrowDbReadEndpointsUseEscrowReadPolicy(string methodName)
    {
        var method = typeof(EscrowStatusController).GetMethod(methodName)!;
        var authorize = method.GetCustomAttributes<AuthorizeAttribute>().ToArray();

        Assert.Contains(authorize, attribute => attribute.Policy == NostroAuthorization.EscrowReadPolicy);
        Assert.Empty(method.GetCustomAttributes<AllowAnonymousAttribute>());
    }

    [Theory]
    [InlineData(nameof(EscrowController.CreateEscrow))]
    [InlineData(nameof(EscrowController.FundEscrow))]
    [InlineData(nameof(EscrowController.ReleaseEscrow))]
    [InlineData(nameof(EscrowController.MultisigApprove))]
    public void WriteEndpointsDoNotOptIntoEntra(string methodName)
    {
        var method = typeof(EscrowController).GetMethod(methodName)!;
        var methodAuthorize = method.GetCustomAttributes<AuthorizeAttribute>().ToArray();
        var classAuthorize = typeof(EscrowController).GetCustomAttributes<AuthorizeAttribute>().ToArray();

        Assert.DoesNotContain(methodAuthorize, attribute =>
            attribute.Policy == NostroAuthorization.EscrowReadPolicy ||
            (attribute.AuthenticationSchemes ?? string.Empty).Contains(NostroAuthorization.EntraScheme, StringComparison.Ordinal));
        Assert.DoesNotContain(classAuthorize, attribute =>
            attribute.Policy == NostroAuthorization.EscrowReadPolicy ||
            (attribute.AuthenticationSchemes ?? string.Empty).Contains(NostroAuthorization.EntraScheme, StringComparison.Ordinal));
    }

    [Fact]
    public async Task AuditTrailProjectsPersistedEvidenceWithoutSignaturesOrAccountNumbers()
    {
        using var db = CreateDatabase();
        db.EscrowSettlements.Add(CreateSettlement());
        await db.SaveChangesAsync();
        var controller = CreateController(db);

        var result = await controller.GetAuditTrail("escrow-1", CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var json = JsonSerializer.Serialize(ok.Value);
        Assert.Contains("\"success\":true", json);
        Assert.Contains("ESCROW_SETTLEMENT_RECORDED", json);
        Assert.Contains("ESCROW_TREASURY_SIGNOFF_RECORDED", json);
        Assert.Contains("ESCROW_LEGAL_SIGNOFF_RECORDED", json);
        Assert.Contains("ESCROW_SETTLEMENT_STATE", json);
        Assert.Contains("\"evidenceComplete\":false", json);
        Assert.DoesNotContain("treasury-secret-signature", json);
        Assert.DoesNotContain("legal-secret-signature", json);
        Assert.DoesNotContain("999888777", json);
    }

    [Fact]
    public async Task AuditTrailUnknownEscrowReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = await controller.GetAuditTrail("missing", CancellationToken.None);

        Assert.IsType<NotFoundObjectResult>(result);
    }

    [Fact]
    public async Task SettlementPreviewProjectsRealPendingEvidence()
    {
        using var db = CreateDatabase();
        db.EscrowSettlements.Add(CreateSettlement());
        await db.SaveChangesAsync();
        var controller = CreateController(db);

        var result = await controller.GetSettlementPreview("escrow-1", CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var json = JsonSerializer.Serialize(ok.Value);
        Assert.Contains("\"success\":true", json);
        Assert.Contains("PENDING_EVIDENCE", json);
        Assert.Contains("BANK_CREDIT_CONFIRMED", json);
        Assert.Contains("\"allMet\":false", json);
        Assert.DoesNotContain("T+0", json);
        Assert.DoesNotContain("PREV-", json);
        Assert.DoesNotContain("999888777", json);
    }

    [Fact]
    public async Task SettlementPreviewReportsSettledOnlyFromPersistedBankCreditEvidence()
    {
        using var db = CreateDatabase();
        var settlement = CreateSettlement();
        settlement.FinalStatus = "SETTLED";
        settlement.BankCreditConfirmed = true;
        settlement.CompletedAt = new DateTime(2026, 12, 1, 11, 0, 0, DateTimeKind.Utc);
        db.EscrowSettlements.Add(settlement);
        await db.SaveChangesAsync();
        var controller = CreateController(db);

        var result = await controller.GetSettlementPreview("escrow-1", CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var json = JsonSerializer.Serialize(ok.Value);
        Assert.Contains("\"estimatedSettlement\":\"SETTLED\"", json);
        Assert.Contains("\"allMet\":true", json);
    }

    [Fact]
    public async Task SettlementPreviewUnknownEscrowReturnsNotFound()
    {
        using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = await controller.GetSettlementPreview("missing", CancellationToken.None);

        Assert.IsType<NotFoundObjectResult>(result);
    }

    private static FabricDbContext CreateDatabase()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .Options;
        return new FabricDbContext(options);
    }

    private static EscrowSettlementEntity CreateSettlement() => new()
    {
        EscrowId = "escrow-1",
        Amount = 9530500m,
        Currency = "ZAR",
        Purpose = "PAYROLL",
        BeneficiaryAccountName = "Employee One",
        BeneficiaryAccountNumber = "999888777",
        BeneficiaryBankName = "Test Bank",
        BeneficiaryRoutingNumber = "123456",
        EscrowContractHash = "contract-hash",
        TreasuryHoldId = "hold-1",
        Uetr = "uetr-1",
        BankInstructionReference = "instruction-1",
        ClientPortalRef = "portal-1",
        FinalStatus = "RELEASED_PENDING_CREDIT",
        InitiatedAt = new DateTime(2026, 12, 1, 8, 0, 0, DateTimeKind.Utc),
        VaultDebitSucceeded = true,
        SwiftDispatchSucceeded = true,
        BankCreditConfirmed = false,
        TreasurySignerName = "Treasury Signer",
        TreasurySignature = "treasury-secret-signature",
        TreasurySignedAt = new DateTime(2026, 12, 1, 9, 0, 0, DateTimeKind.Utc),
        LegalSignerName = "Legal Signer",
        LegalSignature = "legal-secret-signature",
        LegalSignedAt = new DateTime(2026, 12, 1, 9, 30, 0, DateTimeKind.Utc),
        CreatedAt = new DateTime(2026, 12, 1, 8, 0, 0, DateTimeKind.Utc),
        UpdatedAt = new DateTime(2026, 12, 1, 10, 0, 0, DateTimeKind.Utc)
    };

    private static EscrowController CreateController(FabricDbContext db) =>
        new(null!, NullLogger<EscrowController>.Instance, null!, null!, db);
}
