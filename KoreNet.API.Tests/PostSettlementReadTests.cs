using System.Security.Claims;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Entities.PostSettlement;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public class PostSettlementReadTests : IDisposable
{
    private readonly FabricDbContext db = new(new DbContextOptionsBuilder<FabricDbContext>()
        .UseInMemoryDatabase(Guid.NewGuid().ToString()).Options);
    private readonly Mock<IVaultEntitlementStore> grants = new(MockBehavior.Strict);
    private readonly PaymentEntity payment = new()
    {
        Id = Guid.NewGuid(), KoreId = Guid.NewGuid(), SourceVaultId = "fixture-vault",
        Currency = "ZAR", Amount = 17m, UETR = Guid.NewGuid()
    };
    private readonly SettlementTransactionEntity row;
    private readonly PostSettlementEvidenceReadController reader;
    private string Key => payment.KoreId.ToString("D");

    public PostSettlementReadTests()
    {
        row = new SettlementTransactionEntity
        {
            Id = Guid.NewGuid(), PaymentId = Key, Currency = "ZAR", Amount = 17m,
            VaultId = payment.SourceVaultId, Uetr = payment.UETR.ToString(), GlPosted = true,
            Status = "SETTLED", SettledAt = DateTime.UtcNow
        };
        db.AddRange(payment, row);
        db.SaveChanges();
        grants.Setup(g => g.IsEntitledAsync("tenant", "reader", "fixture-vault", 17m, "ZAR", default))
            .ReturnsAsync(true);
        reader = new(db, grants.Object, NullLogger<PostSettlementEvidenceReadController>.Instance)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    User = new ClaimsPrincipal(new ClaimsIdentity(new[]
                    {
                        new Claim("tenant", "tenant"), new Claim(ClaimTypes.NameIdentifier, "reader")
                    }, "test"))
                }
            }
        };
    }

    private PostSettlementController Status() => new(NullLogger<PostSettlementController>.Instance,
        new ConfigurationBuilder().Build(), null!, null!, null!, db);

    private static JsonElement Body(IActionResult result) => JsonSerializer.SerializeToElement(
        Assert.IsType<OkObjectResult>(result).Value, new JsonSerializerOptions(JsonSerializerDefaults.Web));

    [Fact]
    public async Task HistoryAndEvidenceReturnOnlyBoundRowsAndStableIds()
    {
        var ack = new BankAckEntity { Id = Guid.NewGuid(), PaymentId = payment.Id,
            AckStatus = "PENDING", MetadataJson = "private-note" };
        db.AddRange(ack, new BankAckEntity { Id = Guid.NewGuid(), PaymentId = Guid.NewGuid() },
            new PaymentStateTransitionEntity { Id = Guid.NewGuid(), PaymentId = payment.Id, Actor = "private-actor" },
            new PostingVisibilityEntity { Id = Guid.NewGuid(), PaymentId = payment.Id, Notes = "private-note" },
            new SettlementConfirmationEntity { Id = Guid.NewGuid(), PaymentId = payment.Id });
        await db.SaveChangesAsync();
        var evidence = Body(await reader.GetPaymentEvidences(Key, default));
        var history = Body(await reader.GetPaymentHistory(Key, default));
        var status = Body(await Status().GetPaymentStatus(Key, default));
        foreach (var value in new[] { evidence, history, status })
        {
            Assert.Equal(row.Id, value.GetProperty("paymentId").GetGuid());
            Assert.Equal(Key, value.GetProperty("koreId").GetString());
            Assert.DoesNotContain("private-", value.GetRawText());
        }
        Assert.Equal(ack.Id, Assert.Single(evidence.GetProperty("bankAcks").EnumerateArray()).GetProperty("id").GetGuid());
        Assert.Single(evidence.GetProperty("settlements").EnumerateArray());
        Assert.Single(evidence.GetProperty("visibilities").EnumerateArray());
        Assert.Single(history.GetProperty("transitions").EnumerateArray());
        Assert.Equal("UNVERIFIED", evidence.GetProperty("bankCredit").GetString());
    }

    [Fact]
    public async Task EmptyEvidenceIsStableAndDoesNotInventAnAcknowledgement()
    {
        var before = Body(await reader.GetPaymentEvidences(Key, default));
        var after = Body(await reader.GetPaymentEvidences(Key, default));
        Assert.Equal(before.GetRawText(), after.GetRawText());
        Assert.Empty(before.GetProperty("bankAcks").EnumerateArray());
        Assert.Equal(row.Id, before.GetProperty("paymentId").GetGuid());
        Assert.False(db.ChangeTracker.HasChanges());
    }

    [Fact]
    public async Task LedgerPostingDoesNotConfirmAvailabilityOrRail()
    {
        var status = Body(await Status().GetPaymentStatus(Key, default));
        Assert.Equal("INTERNAL_GL_POSTED", status.GetProperty("visibilityState").GetString());
        Assert.Equal(JsonValueKind.Null, status.GetProperty("rail").ValueKind);
        Assert.Equal(JsonValueKind.Null, status.GetProperty("isFrozen").ValueKind);
        var uetr = Body(await Status().SearchPaymentByUetr(row.Uetr!, default)).GetProperty("paymentStatus");
        Assert.Equal(JsonValueKind.Null, uetr.GetProperty("customerVisible").ValueKind);
        Assert.Equal(JsonValueKind.Null, uetr.GetProperty("fundsAvailable").ValueKind);
    }

    [Fact]
    public async Task DuplicateSettlementIsNotResolvedByRecency()
    {
        db.Add(new SettlementTransactionEntity { Id = Guid.NewGuid(), PaymentId = Key,
            Uetr = row.Uetr, Status = "PENDING", CreatedAt = DateTime.UtcNow });
        await db.SaveChangesAsync();
        Assert.IsType<ConflictObjectResult>(await reader.GetPaymentHistory(Key, default));
        Assert.IsType<ConflictObjectResult>(await Status().GetPaymentStatus(Key, default));
        Assert.IsType<ConflictObjectResult>(await Status().SearchPaymentByUetr(row.Uetr!, default));
    }

    [Theory]
    [InlineData("currency")]
    [InlineData("vault")]
    [InlineData("amount")]
    [InlineData("uetr")]
    [InlineData("missing")]
    public async Task MismatchedOrMissingSettlementIsNotEvidence(string field)
    {
        switch (field)
        {
            case "currency": row.Currency = "USD"; break;
            case "vault": row.VaultId = "unrelated"; break;
            case "amount": row.Amount += 1m; break;
            case "uetr": row.Uetr = Guid.NewGuid().ToString(); break;
            case "missing": db.Remove(row); break;
        }
        await db.SaveChangesAsync();
        Assert.IsType<ConflictObjectResult>(await reader.GetPaymentEvidences(Key, default));
    }

    [Fact]
    public async Task DeniesUnknownAndUnentitledLookups()
    {
        var policy = Assert.Single(typeof(PostSettlementEvidenceReadController)
            .GetCustomAttributes(typeof(AuthorizeAttribute), false).Cast<AuthorizeAttribute>());
        Assert.Equal("TransfersRead", policy.Policy);
        Assert.IsType<BadRequestObjectResult>(await reader.GetPaymentEvidences("invalid", default));
        Assert.IsType<ForbidResult>(await reader.GetPaymentEvidences(Guid.NewGuid().ToString(), default));
        grants.Setup(g => g.IsEntitledAsync("tenant", "reader", "fixture-vault", 17m, "ZAR", default))
            .ReturnsAsync(false);
        Assert.IsType<ForbidResult>(await reader.GetPaymentEvidences(Key, default));
        reader.HttpContext.User = new ClaimsPrincipal();
        Assert.IsType<ForbidResult>(await reader.GetPaymentHistory(Key, default));
    }

    [Fact]
    public async Task InvalidOrAmbiguousIdentifiersDoNotReturnRecords()
    {
        Assert.IsType<BadRequestObjectResult>(await Status().SearchPaymentByUetr(new string('x', 36), default));
        Assert.IsType<BadRequestObjectResult>(await Status().GetPaymentStatus(Guid.Empty.ToString(), default));
        db.Add(new PaymentEntity { Id = payment.KoreId, KoreId = Guid.NewGuid(), SourceVaultId = "fixture-vault" });
        await db.SaveChangesAsync();
        Assert.IsType<ForbidResult>(await reader.GetPaymentEvidences(Key, default));
    }

    [Fact]
    public async Task EntitlementFailureNeverReturnsAFalseNegativeOrInternalDetails()
    {
        grants.Setup(g => g.IsEntitledAsync("tenant", "reader", "fixture-vault", 17m, "ZAR", default))
            .ThrowsAsync(new InvalidOperationException("sensitive-internal-info"));
        var result = Assert.IsType<ObjectResult>(await reader.GetPaymentHistory(Key, default));
        Assert.Equal(503, result.StatusCode);
        Assert.DoesNotContain("sensitive-internal-info", JsonSerializer.Serialize(result.Value));
    }

    public void Dispose() => db.Dispose();
}
