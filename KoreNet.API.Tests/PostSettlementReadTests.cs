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
using KoreNet.API.Messaging;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public class PostSettlementReadTests : IDisposable
{
    private readonly FabricDbContext db = new(new DbContextOptionsBuilder<FabricDbContext>()
        .UseInMemoryDatabase(Guid.NewGuid().ToString()).Options);
    private readonly Mock<IVaultEntitlementStore> grants = new(MockBehavior.Strict);
    private readonly Mock<IEventPublisher> events = new();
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
        reader = new(db, grants.Object, events.Object, NullLogger<PostSettlementEvidenceReadController>.Instance)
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

    private static JsonElement Body(IActionResult result) => JsonSerializer.SerializeToElement(
        Assert.IsType<OkObjectResult>(result).Value, new JsonSerializerOptions(JsonSerializerDefaults.Web));

    [Fact]
    public async Task RecoveryReturnsOnlyEntitledRegisteredNonTerminalRows()
    {
        row.Status = "SETTLEMENT_PENDING_GL_POST";
        row.CreatedAt = DateTime.UtcNow.AddHours(-2);
        row.Amount = payment.Amount = 17.123m;
        grants.Setup(g => g.IsEntitledAsync("tenant", "reader", "fixture-vault", 17.123m, "ZAR", default))
            .ReturnsAsync(true);
        var other = new PaymentEntity { Id = Guid.NewGuid(), KoreId = Guid.NewGuid(),
            SourceVaultId = "unentitled-vault", Currency = "USD", Amount = 200m };
        db.AddRange(other, new SettlementTransactionEntity { Id = Guid.NewGuid(),
            PaymentId = other.KoreId.ToString("D"), VaultId = other.SourceVaultId,
            Currency = "USD", Amount = 200m, Status = "PENDING", CreatedAt = row.CreatedAt },
            new SettlementTransactionEntity { Id = Guid.NewGuid(), PaymentId = "unregistered-key",
                Currency = "USD", Amount = 300m, Status = "PENDING", CreatedAt = row.CreatedAt });
        grants.Setup(g => g.IsEntitledAsync("tenant", "reader", "unentitled-vault", 200m, "USD", default))
            .ReturnsAsync(false);
        await db.SaveChangesAsync();

        var result = Body(await reader.GetRecoveryPending(1, 20, null, default));
        Assert.Equal("FABRIC_AZURE_SQL_SCOPED", result.GetProperty("source").GetString());
        Assert.Equal("BOUNDED_REGISTERED_SCOPE", result.GetProperty("coverage").GetString());
        var item = Assert.Single(result.GetProperty("stuckPayments").EnumerateArray());
        Assert.Equal(row.Id, item.GetProperty("id").GetGuid());
        Assert.Equal("17.123", item.GetProperty("amount").GetString());
        Assert.True(item.GetProperty("glPosted").GetBoolean());
        Assert.Equal("UNVERIFIED", item.GetProperty("bankCredit").GetString());
        Assert.False(item.GetProperty("canRetry").GetBoolean());
        Assert.DoesNotContain(other.KoreId.ToString(), result.GetRawText());
        Assert.DoesNotContain("unregistered-key", result.GetRawText());
        Assert.Empty(Body(await reader.GetRecoveryPending(1, 20, "PENDING", default))
            .GetProperty("stuckPayments").EnumerateArray());
        Assert.False(db.ChangeTracker.HasChanges());
    }

    [Fact]
    public async Task RecoveryRejectsUnauthenticatedCallerAndInvalidBounds()
    {
        Assert.IsType<BadRequestObjectResult>(await reader.GetRecoveryPending(0, 20, null, default));
        Assert.IsType<BadRequestObjectResult>(await reader.GetRecoveryPending(1, 201, null, default));
        reader.HttpContext.User = new ClaimsPrincipal();
        Assert.IsType<ForbidResult>(await reader.GetRecoveryPending(1, 20, null, default));
    }

    [Fact]
    public async Task RecoveryEntitlementOutageIsNotAnEmptySuccess()
    {
        row.Status = "PENDING";
        row.CreatedAt = DateTime.UtcNow.AddHours(-2);
        await db.SaveChangesAsync();
        grants.Setup(g => g.IsEntitledAsync("tenant", "reader", "fixture-vault", 17m, "ZAR", default))
            .ThrowsAsync(new InvalidOperationException("private"));
        var failure = Assert.IsType<ObjectResult>(await reader.GetRecoveryPending(1, 20, null, default));
        Assert.Equal(503, failure.StatusCode);
        Assert.DoesNotContain("private", JsonSerializer.Serialize(failure.Value));
    }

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
        var status = Body(await reader.GetPaymentStatus(Key, default));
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
        var status = Body(await reader.GetPaymentStatus(Key, default));
        Assert.Equal("INTERNAL_GL_POSTED", status.GetProperty("visibilityState").GetString());
        Assert.Equal(JsonValueKind.Null, status.GetProperty("settled").ValueKind);
        Assert.Equal(JsonValueKind.Null, status.GetProperty("rail").ValueKind);
        Assert.Equal(JsonValueKind.Null, status.GetProperty("isFrozen").ValueKind);
        var uetr = Body(await reader.SearchPaymentByUetr(row.Uetr!, default)).GetProperty("paymentStatus");
        Assert.Equal("UNVERIFIED", uetr.GetProperty("settlementStatus").GetString());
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
        Assert.IsType<ConflictObjectResult>(await reader.GetPaymentStatus(Key, default));
        Assert.IsType<ConflictObjectResult>(await reader.SearchPaymentByUetr(row.Uetr!, default));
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
        Assert.IsType<BadRequestObjectResult>(await reader.SearchPaymentByUetr(new string('x', 36), default));
        Assert.IsType<BadRequestObjectResult>(await reader.GetPaymentStatus(Guid.Empty.ToString(), default));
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
        events.Verify(e => e.PublishAsync("korenet-payment-errors", It.IsAny<object>(),
            It.IsAny<CancellationToken>()), Times.Once);
        Assert.DoesNotContain("sensitive-internal-info", JsonSerializer.Serialize(events.Invocations.Single().Arguments[1]));
        Assert.DoesNotContain("sensitive-internal-info", JsonSerializer.Serialize(result.Value));
    }

    [Fact]
    public async Task ScopedAccessRequiresTheSameGrantAndLedgerBinding()
    {
        var result = Body(await reader.CheckReadAccess(Key, default));
        Assert.True(result.GetProperty("allowed").GetBoolean());
        Assert.Equal(row.Id, result.GetProperty("paymentId").GetGuid());
        Assert.Equal(Key, result.GetProperty("koreId").GetString());
        row.Amount += 1m;
        await db.SaveChangesAsync();
        Assert.IsType<ConflictObjectResult>(await reader.CheckReadAccess(Key, default));
        reader.HttpContext.User = new ClaimsPrincipal();
        Assert.IsType<ForbidResult>(await reader.CheckReadAccess(Key, default));
    }

    [Fact]
    public async Task PaymentAliasesAndCompactUetrResolveToOneBoundSettlement()
    {
        row.Uetr = payment.UETR!.Value.ToString("N");
        await db.SaveChangesAsync();
        foreach (var alias in new[] { Key, payment.Id.ToString("D"), row.Uetr, payment.UETR.Value.ToString("D") })
        {
            var record = Body(await reader.GetPaymentEvidences(alias, default));
            Assert.Equal(row.Id, record.GetProperty("paymentId").GetGuid());
        }
        Assert.Equal(row.Id, Body(await reader.SearchPaymentByUetr(row.Uetr, default)).GetProperty("paymentId").GetGuid());
        Assert.IsType<ForbidResult>(await reader.SearchPaymentByUetr(Key, default));
    }

    [Fact]
    public async Task StatusAndUetrRequireVaultAccessEvenForKnownKeys()
    {
        reader.HttpContext.User = new ClaimsPrincipal();
        Assert.IsType<ForbidResult>(await reader.GetPaymentStatus(Key, default));
        Assert.IsType<ForbidResult>(await reader.SearchPaymentByUetr(row.Uetr!, default));
    }

    [Fact]
    public async Task EqualAmountsFromSameVaultRemainSeparateByPaymentKey()
    {
        var other = new PaymentEntity
        {
            Id = Guid.NewGuid(), KoreId = Guid.NewGuid(), UETR = Guid.NewGuid(),
            SourceVaultId = payment.SourceVaultId, Currency = payment.Currency, Amount = payment.Amount
        };
        var second = new SettlementTransactionEntity
        {
            Id = Guid.NewGuid(), PaymentId = other.Id.ToString("D"), Uetr = other.UETR.ToString(),
            VaultId = other.SourceVaultId, Amount = other.Amount, Currency = other.Currency,
            Status = "PENDING", GlPosted = false, CreatedAt = DateTime.UtcNow
        };
        var acknowledgement = new BankAckEntity
        {
            Id = Guid.NewGuid(), PaymentId = other.Id, AckStatus = "PENDING"
        };
        db.AddRange(other, second, acknowledgement);
        await db.SaveChangesAsync();
        foreach (var (entry, ledger) in new[] { (payment, row), (other, second) })
        {
            var key = entry.KoreId.ToString("D");
            var status = Body(await reader.GetPaymentStatus(key, default));
            Assert.Equal(ledger.Id, status.GetProperty("paymentId").GetGuid());
            Assert.Equal(ledger.Status, status.GetProperty("currentState").GetString());
            var byReference = Body(await reader.SearchPaymentByUetr(entry.UETR!.Value.ToString("D"), default));
            Assert.Equal(ledger.Id, byReference.GetProperty("paymentId").GetGuid());
            var access = Body(await reader.CheckReadAccess(entry.Id.ToString("D"), default));
            Assert.Equal(ledger.Id, access.GetProperty("paymentId").GetGuid());
            var evidence = Body(await reader.GetPaymentEvidences(key, default));
            var acks = evidence.GetProperty("bankAcks").EnumerateArray();
            if (entry.Id == payment.Id) Assert.Empty(acks);
            else Assert.Equal(acknowledgement.Id, Assert.Single(acks).GetProperty("id").GetGuid());
        }
        Assert.Equal(2, await db.SettlementTransactions.CountAsync());
        Assert.False(db.ChangeTracker.HasChanges());
    }

    [Fact]
    public async Task ReceiverAndUetrAreSourcedFromBoundPaymentEvenIfSettlementNamesSender()
    {
        payment.ReceiverInstitution = "Recorded Receiver";
        row.BankName = "Sender Name";
        row.Uetr = " ";
        await db.SaveChangesAsync();
        var status = Body(await reader.GetPaymentStatus(Key, default));
        var legacy = Body(await reader.LegacyExecutionStatus(Key, default));
        var execution = Body(await reader.ExecutionStatus(Key, default));
        var query = Body(await reader.ExecutionQuery(Key, default));
        foreach (var value in new[] { status, legacy, execution, query })
        {
            Assert.Equal("Recorded Receiver", value.GetProperty("receiverInstitution").GetString());
            Assert.Equal("PAYMENT_RECEIVER", value.GetProperty("receiverInstitutionSource").GetString());
            Assert.Equal(payment.UETR, value.GetProperty("uetr").GetGuid());
            Assert.Equal("PAYMENT", value.GetProperty("uetrSource").GetString());
            Assert.Equal("UNVERIFIED", value.GetProperty("bankCredit").GetString());
        }
        Assert.Equal(Key, execution.GetProperty("paymentId").GetString());
        Assert.Equal(row.Id, execution.GetProperty("settlementRowId").GetGuid());
        Assert.Equal(payment.CurrentState, execution.GetProperty("status").GetString());
        Assert.Equal("UNVERIFIED", execution.GetProperty("executionStatus").GetString());
    }

    [Fact]
    public async Task BlankReferencesDoNotBorrowSenderOrTrackingIdentifiers()
    {
        payment.ReceiverInstitution = " None ";
        row.BankName = "Sender";
        payment.UETR = null;
        row.Uetr = null;
        await db.SaveChangesAsync();
        var status = Body(await reader.GetPaymentStatus(Key, default));
        Assert.Equal(JsonValueKind.Null, status.GetProperty("receiverInstitution").ValueKind);
        Assert.Equal(JsonValueKind.Null, status.GetProperty("uetr").ValueKind);
        Assert.Equal("UNRECORDED", status.GetProperty("uetrSource").GetString());
        row.Uetr = Key;
        await db.SaveChangesAsync();
        Assert.IsType<ConflictObjectResult>(await reader.ExecutionStatus(Key, default));
    }

    [Fact]
    public async Task LinkedSettlementReferenceIsLabelledAndCannotBelongToAnotherPayment()
    {
        var reference = payment.UETR!.Value;
        payment.UETR = null;
        await db.SaveChangesAsync();
        var status = Body(await reader.GetPaymentStatus(Key, default));
        Assert.Equal(reference, status.GetProperty("uetr").GetGuid());
        Assert.Equal("LINKED_SETTLEMENT", status.GetProperty("uetrSource").GetString());
        db.Add(new PaymentEntity { Id = Guid.NewGuid(), KoreId = Guid.NewGuid(),
            UETR = reference, SourceVaultId = payment.SourceVaultId });
        await db.SaveChangesAsync();
        Assert.IsType<ConflictObjectResult>(await reader.GetPaymentStatus(Key, default));
    }

    [Fact]
    public async Task ExecutionAliasesRequireVaultEntitlement()
    {
        grants.Setup(g => g.IsEntitledAsync("tenant", "reader", "fixture-vault", 17m, "ZAR", default))
            .ReturnsAsync(false);
        Assert.IsType<ForbidResult>(await reader.LegacyExecutionStatus(Key, default));
        Assert.IsType<ForbidResult>(await reader.ExecutionStatus(Key, default));
        Assert.IsType<ForbidResult>(await reader.ExecutionQuery(Key, default));
    }

    [Fact]
    public async Task ProbeUnavailableWithoutWriteDependenciesIsNeverAHealthyResult()
    {
        var probe = new PaymentExecutionProbeController(NullLogger<PaymentExecutionProbeController>.Instance)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext
                { RequestServices = Mock.Of<IServiceProvider>() } }
        };
        Assert.Equal(503, Assert.IsType<ObjectResult>(await probe.HealthCheck(default)).StatusCode);
        Assert.Equal(503, Assert.IsType<ObjectResult>(await probe.Readiness(default)).StatusCode);
    }

    private const string Operation = "ASTL-202610162319350000-1234abcd";

    [Theory]
    [InlineData("INTERNAL", false, "Operations ID")]
    [InlineData("DLT", true, "UETR")]
    [InlineData("SWIFT", true, "UETR")]
    [InlineData("SWIFT", false, "UETR")]
    [InlineData("UNKNOWN", false, "UETR")]
    public async Task OperationIsIndependentOfRailAndUetr(string rail, bool hasUetr, string expected)
    {
        payment.Rail = rail;
        if (!hasUetr) { payment.UETR = null; row.Uetr = null; }
        row.Metadata = JsonSerializer.Serialize(new { koreId = Key, atomicSettlementId = Operation,
            runId = "run-fixture", destinationAccount = "private-value" });
        await db.SaveChangesAsync();
        var results = new System.Collections.Generic.List<IActionResult> { await reader.GetPaymentStatus(Key, default),
            await reader.ExecutionStatus(Key, default) };
        if (hasUetr) results.Add(await reader.SearchPaymentByUetr(row.Uetr!, default));
        foreach (var result in results)
        {
            var body = Body(result);
            Assert.Equal(Operation, body.GetProperty("operationId").GetString());
            Assert.Equal("LINKED_ATOMIC_SETTLEMENT", body.GetProperty("operationIdSource").GetString());
            Assert.Equal(row.Uetr, body.GetProperty("uetr").GetString());
            var display = body.GetProperty("displayReference");
            Assert.Equal(expected, display.GetProperty("label").GetString());
            Assert.Equal(expected == "UETR" ? row.Uetr : Operation, display.GetProperty("value").GetString());
            Assert.DoesNotContain("private-value", body.ToString());
            Assert.DoesNotContain("run-fixture", body.ToString());
        }
        Assert.IsType<BadRequestObjectResult>(await reader.SearchPaymentByUetr(Operation, default));
    }

    [Theory]
    [InlineData("garbage")]
    [InlineData("[]")]
    [InlineData("{\"koreId\":\"KEY\",\"runId\":\"OP\",\"trackingId\":\"OP\"}")]
    [InlineData("{\"koreId\":\"OTHER\",\"atomicSettlementId\":\"OP\"}")]
    [InlineData("{\"koreId\":\"KEY\",\"atomicSettlementId\":\"KEY\"}")]
    [InlineData("{\"koreId\":\"KEY\",\"atomicSettlementId\":\"OP\",\"runId\":\"OP\"}")]
    [InlineData("{\"koreId\":\"KEY\",\"atomicSettlementId\":\"OP\",\"operationId\":\"different\"}")]
    [InlineData("{\"koreId\":\"KEY\",\"atomicSettlementId\":\"OP\",\"atomicSettlementId\":\"OP\"}")]
    public async Task UnboundOrAmbiguousIdsNeverFillEitherField(string metadata)
    {
        payment.Rail = "INTERNAL";
        payment.UETR = null;
        row.Uetr = null;
        row.Metadata = metadata.Replace("KEY", Key).Replace("OTHER", Guid.NewGuid().ToString()).Replace("OP", Operation);
        await db.SaveChangesAsync();
        var status = Body(await reader.GetPaymentStatus(Key, default));
        Assert.Null(status.GetProperty("operationId").GetString());
        Assert.Equal("UNVERIFIED", status.GetProperty("operationIdSource").GetString());
        Assert.Null(status.GetProperty("displayReference").GetProperty("value").GetString());
    }

    public void Dispose() => db.Dispose();
}
