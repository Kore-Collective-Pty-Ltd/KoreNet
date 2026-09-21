using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Common.Fabric.SettlementTruth;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Settlement;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class GfoForcedSettlementControllerTests
{
    [Fact]
    public async Task ForcedSettle_MissingRequiredFields_DoesNotExecuteSettlement()
    {
        await using var db = CreateDatabase();
        var settlement = new Mock<IUniversalSettlementService>();
        var controller = CreateController(db, settlement: settlement);

        var result = await controller.ForcedSettle(Json("""{"koreId":"KID-1"}"""), CancellationToken.None);

        Assert.IsType<BadRequestObjectResult>(result);
        settlement.Verify(
            service => service.InitiateSettlementAsync(It.IsAny<SettlementRequest>(), It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Fact]
    public async Task ForcedSettle_UnknownPayment_DoesNotExecuteSettlement()
    {
        await using var db = CreateDatabase();
        var settlement = new Mock<IUniversalSettlementService>();
        var controller = CreateController(db, settlement: settlement);

        var result = await controller.ForcedSettle(ValidRequest(), CancellationToken.None);

        Assert.IsType<NotFoundObjectResult>(result);
        settlement.Verify(
            service => service.InitiateSettlementAsync(It.IsAny<SettlementRequest>(), It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Fact]
    public async Task ForcedSettle_IncompleteExecutionEvidence_RoutesErrorAndPreservesState()
    {
        await using var db = CreateDatabase();
        var transaction = new SettlementTransactionEntity
        {
            Id = Guid.NewGuid(),
            PaymentId = "KID-1",
            Uetr = "11111111-1111-1111-1111-111111111111",
            Status = "PENDING_CLEARING",
            Amount = 125.50m,
            Currency = "USD",
            VaultId = "VAULT-1",
            AccountNumber = "BENEFICIARY-1",
            BankName = "Example Bank",
            CreatedAt = DateTime.UtcNow
        };
        db.SettlementTransactions.Add(transaction);
        await db.SaveChangesAsync();

        var lick = new Mock<IUniversalLickService>();
        lick.Setup(service => service.GenerateLickSignatureAsync(
                It.IsAny<string>(), "gfo-settlement", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new LickSignatureResult
            {
                Success = true,
                Signature = "real-signature-from-test-boundary",
                Timestamp = "1774300000"
            });
        var settlement = new Mock<IUniversalSettlementService>();
        settlement.Setup(service => service.InitiateSettlementAsync(
                It.IsAny<SettlementRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new SettlementResult
            {
                Success = true,
                SettlementId = "SETTLEMENT-1",
                SettledAmount = transaction.Amount,
                SettledCurrency = transaction.Currency,
                SettledAt = DateTime.UtcNow,
                TransactionHash = string.Empty
            });
        var events = new Mock<IEventPublisher>();
        events.Setup(publisher => publisher.PublishAsync(
                "korenet-settlement-errors", It.IsAny<object>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        var controller = CreateController(db, lick, settlement, events);

        var result = await controller.ForcedSettle(ValidRequest(), CancellationToken.None);

        var failure = Assert.IsType<ObjectResult>(result);
        Assert.Equal(StatusCodes.Status502BadGateway, failure.StatusCode);
        events.Verify(publisher => publisher.PublishAsync(
            "korenet-settlement-errors", It.IsAny<object>(), It.IsAny<CancellationToken>()), Times.Once);
        Assert.Equal("PENDING_CLEARING", transaction.Status);
        Assert.Null(transaction.SettlementReference);
        Assert.Null(transaction.SettledAt);
    }

    [Fact]
    public async Task ForcedSettle_IneligibleRail_DoesNotClaimOrExecute()
    {
        await using var db = CreateDatabase();
        db.SettlementTransactions.Add(ValidTransaction());
        await db.SaveChangesAsync();
        var settlement = new Mock<IUniversalSettlementService>();
        var railEligibility = new Mock<ISettlementRailEligibilityService>();
        railEligibility.Setup(service => service.IsEligibleAsync(
                "SWIFT", "USD", It.IsAny<string?>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(false);
        var guard = new Mock<IForcedSettlementExecutionGuard>();
        var controller = CreateController(
            db,
            settlement: settlement,
            railEligibility: railEligibility,
            executionGuard: guard);

        var result = await controller.ForcedSettle(ValidRequest(), CancellationToken.None);

        Assert.IsType<ConflictObjectResult>(result);
        guard.Verify(service => service.TryClaimAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
        settlement.Verify(service => service.InitiateSettlementAsync(
            It.IsAny<SettlementRequest>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ForcedSettle_NoApprovalOnRecord_FailsClosedAndDoesNotClaim()
    {
        await using var db = CreateDatabase();
        db.SettlementTransactions.Add(ValidTransaction());
        await db.SaveChangesAsync();
        var settlement = new Mock<IUniversalSettlementService>();
        var guard = new Mock<IForcedSettlementExecutionGuard>();
        var approvalWorkflow = new Mock<KoreNet.API.Services.IApprovalWorkflowService>();
        approvalWorkflow.Setup(service => service.GetApprovalByPaymentAsync(
                It.IsAny<string>(), It.IsAny<string?>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((KoreNet.API.Models.ApprovalRequest?)null);
        var controller = CreateController(
            db, settlement: settlement, executionGuard: guard, approvalWorkflow: approvalWorkflow);

        var result = await controller.ForcedSettle(ValidRequest(), CancellationToken.None);

        var failure = Assert.IsType<ObjectResult>(result);
        Assert.Equal(403, failure.StatusCode);
        guard.Verify(service => service.TryClaimAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
        settlement.Verify(service => service.InitiateSettlementAsync(
            It.IsAny<SettlementRequest>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ForcedSettle_ApprovalNotYetGranted_FailsClosedAndDoesNotClaim()
    {
        await using var db = CreateDatabase();
        db.SettlementTransactions.Add(ValidTransaction());
        await db.SaveChangesAsync();
        var settlement = new Mock<IUniversalSettlementService>();
        var guard = new Mock<IForcedSettlementExecutionGuard>();
        var approvalWorkflow = new Mock<KoreNet.API.Services.IApprovalWorkflowService>();
        approvalWorkflow.Setup(service => service.GetApprovalByPaymentAsync(
                It.IsAny<string>(), It.IsAny<string?>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new KoreNet.API.Models.ApprovalRequest
            {
                RequestId = "approval-1",
                PaymentId = "KID-1",
                Amount = 125.50m,
                Currency = "USD",
                ToAddress = "BENEFICIARY-1",
                Status = KoreNet.API.Models.ApprovalStatus.Pending
            });
        var controller = CreateController(
            db, settlement: settlement, executionGuard: guard, approvalWorkflow: approvalWorkflow);

        var result = await controller.ForcedSettle(ValidRequest(), CancellationToken.None);

        var failure = Assert.IsType<ObjectResult>(result);
        Assert.Equal(403, failure.StatusCode);
        guard.Verify(service => service.TryClaimAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
        settlement.Verify(service => service.InitiateSettlementAsync(
            It.IsAny<SettlementRequest>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ForcedSettle_ApprovalAmountMismatch_FailsClosedAndDoesNotClaim()
    {
        await using var db = CreateDatabase();
        db.SettlementTransactions.Add(ValidTransaction());
        await db.SaveChangesAsync();
        var settlement = new Mock<IUniversalSettlementService>();
        var guard = new Mock<IForcedSettlementExecutionGuard>();
        var approvalWorkflow = new Mock<KoreNet.API.Services.IApprovalWorkflowService>();
        approvalWorkflow.Setup(service => service.GetApprovalByPaymentAsync(
                It.IsAny<string>(), It.IsAny<string?>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new KoreNet.API.Models.ApprovalRequest
            {
                RequestId = "approval-1",
                PaymentId = "KID-1",
                Amount = 999.99m,
                Currency = "USD",
                ToAddress = "BENEFICIARY-1",
                Status = KoreNet.API.Models.ApprovalStatus.Approved
            });
        var controller = CreateController(
            db, settlement: settlement, executionGuard: guard, approvalWorkflow: approvalWorkflow);

        var result = await controller.ForcedSettle(ValidRequest(), CancellationToken.None);

        Assert.IsType<ConflictObjectResult>(result);
        guard.Verify(service => service.TryClaimAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
        settlement.Verify(service => service.InitiateSettlementAsync(
            It.IsAny<SettlementRequest>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Theory]
    [InlineData(ForcedSettlementClaimStatus.AttemptNotFound)]
    [InlineData(ForcedSettlementClaimStatus.AlreadyClaimed)]
    public async Task ForcedSettle_UnclaimableAttempt_DoesNotExecute(ForcedSettlementClaimStatus claimStatus)
    {
        await using var db = CreateDatabase();
        db.SettlementTransactions.Add(ValidTransaction());
        await db.SaveChangesAsync();
        var settlement = new Mock<IUniversalSettlementService>();
        var guard = new Mock<IForcedSettlementExecutionGuard>();
        guard.Setup(service => service.TryClaimAsync(
                "attempt-1", "correlation-1", It.IsAny<CancellationToken>()))
            .ReturnsAsync(claimStatus);
        var controller = CreateController(db, settlement: settlement, executionGuard: guard);

        var result = await controller.ForcedSettle(ValidRequest(), CancellationToken.None);

        Assert.IsType<ConflictObjectResult>(result);
        settlement.Verify(service => service.InitiateSettlementAsync(
            It.IsAny<SettlementRequest>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ForcedSettle_CompleteExecutionEvidence_PersistsCanonicalResult()
    {
        await using var db = CreateDatabase();
        var transaction = new SettlementTransactionEntity
        {
            Id = Guid.NewGuid(),
            PaymentId = "KID-1",
            Uetr = "11111111-1111-1111-1111-111111111111",
            Status = "PENDING_CLEARING",
            Amount = 125.50m,
            Currency = "USD",
            VaultId = "VAULT-1",
            AccountNumber = "BENEFICIARY-1",
            BankName = "Example Bank",
            CreatedAt = DateTime.UtcNow
        };
        db.SettlementTransactions.Add(transaction);
        await db.SaveChangesAsync();

        var lick = new Mock<IUniversalLickService>();
        lick.Setup(service => service.GenerateLickSignatureAsync(
                It.IsAny<string>(), "gfo-settlement", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new LickSignatureResult
            {
                Success = true,
                Signature = "real-signature-from-test-boundary",
                Timestamp = "1774300000"
            });
        var settledAt = DateTime.UtcNow;
        var settlement = new Mock<IUniversalSettlementService>();
        settlement.Setup(service => service.InitiateSettlementAsync(
                It.Is<SettlementRequest>(request =>
                    request.Amount == transaction.Amount &&
                    request.Currency == transaction.Currency &&
                    request.SourceAccount == transaction.VaultId &&
                    request.DestinationAccount == transaction.AccountNumber &&
                    request.RequiredSignatures == 1 &&
                    request.Signatures.Count == 1),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(new SettlementResult
            {
                Success = true,
                SettlementId = "SETTLEMENT-1",
                SettledAmount = transaction.Amount,
                SettledCurrency = transaction.Currency,
                SettledAt = settledAt,
                TransactionHash = "transaction-hash-1",
                ComplianceProof = "compliance-proof-1",
                ULLBroadcastId = "ull-broadcast-1"
            });
        var audit = new Mock<IAuditTrail>();
        audit.Setup(trail => trail.LogAsync("GFO.FORCED_SETTLE", It.IsAny<object>()))
            .Returns(Task.CompletedTask);
        var controller = CreateController(db, lick, settlement, audit: audit);

        var result = await controller.ForcedSettle(ValidRequest(), CancellationToken.None);

        Assert.IsType<OkObjectResult>(result);
        Assert.Equal("SETTLED_CONFIRMED", transaction.Status);
        Assert.Equal("transaction-hash-1", transaction.SettlementReference);
        Assert.Equal(settledAt, transaction.SettledAt);
        audit.Verify(trail => trail.LogAsync("GFO.FORCED_SETTLE", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task ForcedKipResync_IncompleteEvidence_RoutesErrorAndPreservesState()
    {
        await using var db = CreateDatabase();
        var transaction = SettledTransaction();
        db.SettlementTransactions.Add(transaction);
        await db.SaveChangesAsync();
        var kipResync = new Mock<IKipResyncOrchestrator>();
        kipResync.Setup(service => service.ResyncPaymentAsync(
                It.IsAny<KipResyncRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new KipResyncResult
            {
                Success = true,
                ResyncId = "resync-1",
                CompletedAt = DateTime.UtcNow
            });
        var events = new Mock<IEventPublisher>();
        events.Setup(publisher => publisher.PublishAsync(
                "korenet-settlement-errors", It.IsAny<object>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        var controller = CreateController(db, events: events, kipResync: kipResync);

        var result = await controller.ForcedKipResync(ValidRequest(), CancellationToken.None);

        var failure = Assert.IsType<ObjectResult>(result);
        Assert.Equal(StatusCodes.Status502BadGateway, failure.StatusCode);
        Assert.Null(transaction.ReconciledAt);
        events.Verify(publisher => publisher.PublishAsync(
            "korenet-settlement-errors", It.IsAny<object>(), It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task ForcedKipResync_CompleteEvidence_PersistsReconciliation()
    {
        await using var db = CreateDatabase();
        var transaction = SettledTransaction();
        db.SettlementTransactions.Add(transaction);
        await db.SaveChangesAsync();
        var completedAt = DateTime.UtcNow;
        var kipResync = new Mock<IKipResyncOrchestrator>();
        kipResync.Setup(service => service.ResyncPaymentAsync(
                It.Is<KipResyncRequest>(request =>
                    request.KoreId == transaction.PaymentId &&
                    request.Uetr == transaction.Uetr &&
                    request.Amount == transaction.Amount &&
                    request.Currency == transaction.Currency),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(CompleteResyncResult(completedAt));
        var audit = new Mock<IAuditTrail>();
        audit.Setup(trail => trail.LogAsync("GFO.FORCED_KIP_RESYNC", It.IsAny<object>()))
            .Returns(Task.CompletedTask);
        var controller = CreateController(db, audit: audit, kipResync: kipResync);

        var result = await controller.ForcedKipResync(ValidRequest(), CancellationToken.None);

        Assert.IsType<OkObjectResult>(result);
        Assert.Equal(completedAt, transaction.ReconciledAt);
        audit.Verify(trail => trail.LogAsync("GFO.FORCED_KIP_RESYNC", It.IsAny<object>()), Times.Once);
    }

    private static FabricDbContext CreateDatabase()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .Options;
        return new FabricDbContext(options);
    }

    private static GfoForcedOperationsController CreateController(
        FabricDbContext db,
        Mock<IUniversalLickService>? lick = null,
        Mock<IUniversalSettlementService>? settlement = null,
        Mock<IEventPublisher>? events = null,
        Mock<IAuditTrail>? audit = null,
        Mock<ISettlementRailEligibilityService>? railEligibility = null,
        Mock<IForcedSettlementExecutionGuard>? executionGuard = null,
        Mock<IKipResyncOrchestrator>? kipResync = null,
        Mock<KoreNet.API.Services.IApprovalWorkflowService>? approvalWorkflow = null)
    {
        if (railEligibility is null)
        {
            railEligibility = new Mock<ISettlementRailEligibilityService>();
            railEligibility.Setup(service => service.IsEligibleAsync(
                    It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string?>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(true);
        }
        if (executionGuard is null)
        {
            executionGuard = new Mock<IForcedSettlementExecutionGuard>();
            executionGuard.Setup(service => service.TryClaimAsync(
                    It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(ForcedSettlementClaimStatus.Claimed);
        }
        if (approvalWorkflow is null)
        {
            approvalWorkflow = new Mock<KoreNet.API.Services.IApprovalWorkflowService>();
            approvalWorkflow.Setup(service => service.GetApprovalByPaymentAsync(
                    It.IsAny<string>(), It.IsAny<string?>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(ApprovedApproval());
        }
        var controller = new GfoForcedOperationsController(
            Mock.Of<ILogger<GfoForcedOperationsController>>(),
            db,
            (lick ?? new Mock<IUniversalLickService>()).Object,
            Mock.Of<IUniversalVisibilityService>(),
            (audit ?? new Mock<IAuditTrail>()).Object,
            Mock.Of<IReconciliationService>(),
            Mock.Of<IUniversalAbstractionLayer>(),
            (settlement ?? new Mock<IUniversalSettlementService>()).Object,
            (events ?? new Mock<IEventPublisher>()).Object,
            railEligibility.Object,
            executionGuard.Object,
            (kipResync ?? new Mock<IKipResyncOrchestrator>()).Object,
            approvalWorkflow.Object);
        controller.ControllerContext = new ControllerContext
        {
            HttpContext = new DefaultHttpContext
            {
                User = new ClaimsPrincipal(new ClaimsIdentity(
                    new[] { new Claim("tenantId", "test-tenant") },
                    "test"))
            }
        };
        return controller;
    }

    private static SettlementTransactionEntity ValidTransaction() => new()
    {
        Id = Guid.NewGuid(),
        PaymentId = "KID-1",
        Uetr = "11111111-1111-1111-1111-111111111111",
        Status = "PENDING_CLEARING",
        Amount = 125.50m,
        Currency = "USD",
        VaultId = "VAULT-1",
        AccountNumber = "BENEFICIARY-1",
        BankName = "Example Bank",
        CreatedAt = DateTime.UtcNow
    };

    private static SettlementTransactionEntity SettledTransaction()
    {
        var transaction = ValidTransaction();
        transaction.Status = "SETTLED_CONFIRMED";
        transaction.SettlementReference = "transaction-hash-1";
        transaction.SettledAt = DateTime.UtcNow.AddMinutes(-1);
        return transaction;
    }

    // Matches ValidTransaction()'s payment/amount/currency/beneficiary so the maker-checker
    // gate (GetApprovalByPaymentAsync) clears by default and tests exercise the logic below it.
    private static KoreNet.API.Models.ApprovalRequest ApprovedApproval() => new()
    {
        RequestId = "approval-1",
        PaymentId = "KID-1",
        Amount = 125.50m,
        Currency = "USD",
        ToAddress = "BENEFICIARY-1",
        Status = KoreNet.API.Models.ApprovalStatus.Approved
    };

    private static KipResyncResult CompleteResyncResult(DateTime completedAt) => new()
    {
        Success = true,
        ResyncId = "resync-1",
        CompletedAt = completedAt,
        LickAuthentication = new global::Common.Fabric.SettlementTruth.LickAuthenticationResult { AllVariantsAuthenticated = true },
        UvActivation = new UvActivationResult { AllVariantsActivated = true },
        ArtifactFetch = new ArtifactFetchResult { Success = true, ArtifactsFound = 13 },
        MissingStages = new List<string>(),
        Reconciliation = new global::Common.Fabric.SettlementTruth.ReconciliationResult
        {
            Success = true,
            Checks = new Dictionary<string, ReconciliationCheck>
            {
                ["GL_MESSAGE_MATCH"] = new() { Passed = true }
            }
        },
        PdfPack = new PdfPackResult { Success = true, PdfUrl = "https://pdf.korenet.cloud/evidence/resync-1.pdf" }
    };

    private static JsonElement ValidRequest() => Json("""
        {
          "koreId": "KID-1",
          "uetr": "11111111-1111-1111-1111-111111111111",
          "bankName": "Example Bank",
          "settlementRail": "SWIFT",
          "idempotencyKey": "attempt-1",
          "correlationId": "correlation-1"
        }
        """);

    private static JsonElement Json(string value) => JsonDocument.Parse(value).RootElement.Clone();
}