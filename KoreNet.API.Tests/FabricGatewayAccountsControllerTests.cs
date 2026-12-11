using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class FabricGatewayAccountsControllerTests
{
    [Fact]
    public async Task ListEntitiesReturnsAuthoritativeLinkedAccountIds()
    {
        await using var db = CreateDatabase();
        db.LinkedBankAccounts.Add(LinkedAccount("LINK-ONE", "VAULT-ONE", "10277185279", 100m));
        db.LinkedBankAccounts.Add(LinkedAccount("LINK-TWO", "VAULT-ONE", "10277185280", 200m));
        await db.SaveChangesAsync();
        var controller = CreateController(db);

        var result = await controller.ListEntities(CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var entities = Assert.IsType<List<string>>(ok.Value);
        Assert.Equal(new[] { "LINK-ONE", "LINK-TWO" }, entities);
    }

    [Fact]
    public async Task UnifiedViewUsesNostroBalanceAndVaultLinkedAccounts()
    {
        await using var db = CreateDatabase();
        db.LinkedBankAccounts.Add(LinkedAccount("LINK-ONE", "VAULT-ONE", "10277185279", 100m));
        db.LinkedBankAccounts.Add(LinkedAccount("LINK-TWO", "VAULT-ONE", "10277185280", 200m));
        db.NostroAccounts.Add(Nostro("10277185279", 1250.25, true));
        await db.SaveChangesAsync();
        var controller = CreateController(db);

        var result = await controller.GetUnifiedView("LINK-ONE", CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        using var payload = JsonDocument.Parse(JsonSerializer.Serialize(ok.Value));
        var root = payload.RootElement;
        Assert.True(root.GetProperty("success").GetBoolean());
        Assert.Equal("LINK-ONE", root.GetProperty("accountId").GetString());
        Assert.Equal("VAULT-ONE", root.GetProperty("entityId").GetString());
        Assert.Equal(1250.25m, root.GetProperty("totalBalance").GetDecimal());
        Assert.Equal("fabric.nostro_accounts", root.GetProperty("balanceSource").GetString());
        var linkedAccounts = root.GetProperty("linkedAccounts").EnumerateArray().Select(item => item.GetString()).ToArray();
        Assert.Equal(new[] { "LINK-ONE", "LINK-TWO" }, linkedAccounts);
    }

    [Fact]
    public async Task SyncUnifiedViewWritesDurableAuditAcknowledgement()
    {
        await using var db = CreateDatabase();
        db.LinkedBankAccounts.Add(LinkedAccount("LINK-ONE", "VAULT-ONE", "10277185279", 100m));
        await db.SaveChangesAsync();
        var controller = CreateController(db);
        controller.ControllerContext = new ControllerContext
        {
            HttpContext = new DefaultHttpContext()
        };
        controller.Request.Headers["X-Correlation-ID"] = "test-correlation";

        var result = await controller.SyncUnifiedView(
            "korenet-ledger",
            new SyncUnifiedViewRequest { AccountId = "LINK-ONE" },
            CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        using var payload = JsonDocument.Parse(JsonSerializer.Serialize(ok.Value));
        Assert.True(payload.RootElement.GetProperty("success").GetBoolean());
        Assert.Equal("durable_audit_event", payload.RootElement.GetProperty("acknowledgement").GetString());
        var audit = Assert.Single(db.AuditEvents);
        Assert.Equal("UnifiedViewSync", audit.EventType);
        Assert.Equal("LINK-ONE", audit.EntityId);
        Assert.Equal("LinkedBankAccount", audit.EntityType);
        Assert.Equal("korenet-ledger", audit.Action);
    }

    [Fact]
    public async Task SyncUnifiedViewUnknownAccountCannotAcknowledge()
    {
        await using var db = CreateDatabase();
        var controller = CreateController(db);

        var result = await controller.SyncUnifiedView(
            "korenet-ledger",
            new SyncUnifiedViewRequest { AccountId = "LINK-MISSING" },
            CancellationToken.None);

        Assert.IsType<NotFoundObjectResult>(result);
        Assert.Empty(db.AuditEvents);
    }

    private static FabricGatewayAccountsController CreateController(FabricDbContext db)
    {
        var configuration = new ConfigurationBuilder().Build();
        var catalog = new FabricGatewayAccountCatalog(
            configuration,
            NullLogger<FabricGatewayAccountCatalog>.Instance);
        return new FabricGatewayAccountsController(
            catalog,
            db,
            NullLogger<FabricGatewayAccountsController>.Instance);
    }

    private static FabricDbContext CreateDatabase()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .Options;
        return new FabricDbContext(options);
    }

    private static LinkedBankAccountEntity LinkedAccount(
        string id,
        string vaultId,
        string accountNumber,
        decimal availableBalance) => new()
    {
        Id = id,
        VaultId = vaultId,
        KoreId = "bryan@korenet.cloud",
        Role = "Treasury",
        AccountName = "Bryan Wayne Maiden Standard Bank Treasury",
        BankName = "Standard Bank of South Africa Limited",
        SwiftCode = "SBZAZAJJ",
        AccountNumber = accountNumber,
        Currency = "ZAR",
        Jurisdiction = "ZA",
        AvailableBalance = availableBalance,
        PendingBalance = 5m,
        IsReconciled = false,
        LinkedAt = DateTime.UtcNow,
        LinkedBy = "bryan@korenet.cloud",
    };

    private static NostroAccountEntity Nostro(string accountNumber, double balance, bool isActive) => new()
    {
        NostroAccountId = $"NOSTRO-{accountNumber}",
        VaultId = "VAULT-ONE",
        BankName = "Standard Bank",
        SwiftCode = "SBZAZAJJ",
        AccountNumber = accountNumber,
        Currency = "ZAR",
        CurrentBalance = balance,
        PendingAmount = 10.75,
        IsActive = isActive,
        IsReconciled = true,
        UpdatedAt = DateTime.UtcNow,
    };
}
