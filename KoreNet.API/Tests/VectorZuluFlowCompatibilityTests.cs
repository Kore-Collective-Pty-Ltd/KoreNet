using System.Text;
using System.Text.Json;
using System.Security.Claims;
using Common.Fabric.Security;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Controllers;
using KoreNet.API.Handlers;
using KoreNet.API.Messaging;
using KoreNet.API.Middleware;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class VectorZuluFlowCompatibilityTests
{
    [Fact]
    public async Task InvalidLickIsRejectedWithoutPersistingProposal()
    {
        var keys = new Mock<ILickKeyService>();
        keys.Setup(service => service.ValidateLickSignatureAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(false);
        var (context, db) = CreateContext(keys.Object, BuildPayload(), "/api/v1/ach/submit");
        var middleware = CreateMiddleware();

        await middleware.InvokeAsync(context);

        Assert.Equal(StatusCodes.Status401Unauthorized, context.Response.StatusCode);
        Assert.Empty(await db.TreasuryTransfers.ToListAsync());
    }

    [Fact]
    public async Task UnauthenticatedBearerIsRejectedEvenWhenLickIsValid()
    {
        var keys = new Mock<ILickKeyService>();
        keys.Setup(service => service.ValidateLickSignatureAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(true);
        var (context, db) = CreateContext(keys.Object, BuildPayload(), "/api/v1/ach/submit");
        context.User = new ClaimsPrincipal(new ClaimsIdentity());

        await CreateMiddleware().InvokeAsync(context);

        Assert.Equal(StatusCodes.Status401Unauthorized, context.Response.StatusCode);
        Assert.Empty(await db.TreasuryTransfers.ToListAsync());
        keys.Verify(service => service.ValidateLickSignatureAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ValidCanonicalLickPersistsOnlyPendingApprovalProposal()
    {
        var keys = new Mock<ILickKeyService>();
        keys.Setup(service => service.ValidateLickSignatureAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), "vector-zulu", It.IsAny<CancellationToken>()))
            .ReturnsAsync(true);
        var (context, db) = CreateContext(keys.Object, BuildPayload(), "/api/v1/ach/submit");
        var middleware = CreateMiddleware();

        await middleware.InvokeAsync(context);

        Assert.Equal(StatusCodes.Status202Accepted, context.Response.StatusCode);
        var proposal = Assert.Single(await db.TreasuryTransfers.ToListAsync());
        Assert.Equal("PENDING_APPROVAL", proposal.Status);
        Assert.Equal("PENDING_APPROVAL", proposal.MovementStatus);
        Assert.Equal("ACH", proposal.Provider);
        Assert.Null(proposal.ProviderReference);
    }

    [Fact]
    public async Task CanonicalVariantUsesCanonicalValidatorEvenWhenNonceIsPresent()
    {
        var keys = new Mock<ILickKeyService>();
        keys.Setup(service => service.ValidateLickSignatureAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), "vector-zulu", It.IsAny<CancellationToken>()))
            .ReturnsAsync(true);
        var (context, _) = CreateContext(keys.Object, BuildPayload(), "/api/v1/payment-mirror/mint");
        var middleware = CreateMiddleware();

        await middleware.InvokeAsync(context);

        Assert.Equal(StatusCodes.Status202Accepted, context.Response.StatusCode);
        keys.Verify(service => service.ValidateUniversalLickSignatureAsync(
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task PersistedProposalIsReturnedAsPendingApprovalStatus()
    {
        var keys = new Mock<ILickKeyService>();
        keys.Setup(service => service.ValidateLickSignatureAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), "vector-zulu", It.IsAny<CancellationToken>()))
            .ReturnsAsync(true);
        var (context, db) = CreateContext(keys.Object, BuildPayload(), "/api/swift/pacs008/submit");
        await CreateMiddleware().InvokeAsync(context);
        var vaultHandler = new Mock<IVaultHandler>();
        var controller = new VectorZuluFlowCompatibilityController(db, vaultHandler.Object);

        var result = await controller.GetPacs002Status(
            "cf404e1a-455b-4a87-a74e-ca81a17c6260",
            CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        Assert.Equal(StatusCodes.Status200OK, ok.StatusCode);
        Assert.Contains("PENDING_APPROVAL", JsonSerializer.Serialize(ok.Value));
        Assert.Contains("PDNG", JsonSerializer.Serialize(ok.Value));
    }

    [Fact]
    public async Task HistoricalSettlementIsReturnedWhenNoProposalExists()
    {
        var keys = new Mock<ILickKeyService>();
        var (_, db) = CreateContext(keys.Object, BuildPayload(), "/unused");
        db.SettlementTransactions.Add(new SettlementTransactionEntity
        {
            Id = Guid.NewGuid(),
            PaymentId = "KID-TRF-PAY-20260715-2e63a5708cce00f2",
            Uetr = "cf404e1a-455b-4a87-a74e-ca81a17c6260",
            Status = "SETTLED",
            GlPosted = true,
            Amount = 1m,
            Currency = "USD",
            CreatedAt = DateTime.UtcNow.AddMinutes(-1),
            SettledAt = DateTime.UtcNow
        });
        await db.SaveChangesAsync();
        var vaultHandler = new Mock<IVaultHandler>();
        var controller = new VectorZuluFlowCompatibilityController(db, vaultHandler.Object);

        var result = await controller.GetPacs002Status(
            "cf404e1a-455b-4a87-a74e-ca81a17c6260",
            CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var json = JsonSerializer.Serialize(ok.Value);
        Assert.Contains("SETTLED", json);
        Assert.Contains("ACCC", json);
        Assert.Contains("settlement-transactions", json);
    }

    private static VectorZuluFlowCompatibilityMiddleware CreateMiddleware() =>
        new(_ => Task.CompletedTask, NullLogger<VectorZuluFlowCompatibilityMiddleware>.Instance);

    private static (DefaultHttpContext Context, FabricDbContext Db) CreateContext(
        ILickKeyService keys,
        string body,
        string path)
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .Options;
        var db = new FabricDbContext(options);
        var publisher = new Mock<IEventPublisher>();
        publisher.Setup(service => service.PublishAsync(It.IsAny<string>(), It.IsAny<object>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        var authentication = new Mock<Microsoft.AspNetCore.Authentication.IAuthenticationService>();
        authentication.Setup(service => service.AuthenticateAsync(It.IsAny<HttpContext>(), It.IsAny<string?>()))
            .ReturnsAsync(AuthenticateResult.NoResult());

        var services = new ServiceCollection()
            .AddSingleton(db)
            .AddSingleton(keys)
            .AddSingleton(publisher.Object)
            .AddSingleton(authentication.Object)
            .BuildServiceProvider();

        var context = new DefaultHttpContext
        {
            RequestServices = services,
            Response = { Body = new MemoryStream() }
        };
        context.Request.Method = HttpMethods.Post;
        context.User = new ClaimsPrincipal(new ClaimsIdentity(
            new[] { new Claim(ClaimTypes.NameIdentifier, "vector-zulu") },
            "Test"));
        context.Request.Path = path;
        context.Request.Body = new MemoryStream(Encoding.UTF8.GetBytes(body));
        context.Request.Headers.Authorization = "Bearer test-token";
        context.Request.Headers["X-Tenant-Id"] = "vector-zulu";
        context.Request.Headers["x-lick-ts"] = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        context.Request.Headers["x-lick-sig"] = "signature";
        context.Request.Headers["x-lick-signer"] = "vector-zulu";
        context.Request.Headers["x-lick-nonce"] = Guid.NewGuid().ToString();
        context.Request.Headers["x-lick-variant"] = "canonical";
        context.Request.Headers["Idempotency-Key"] = Guid.NewGuid().ToString();
        return (context, db);
    }

    private static string BuildPayload() => JsonSerializer.Serialize(new
    {
        uetr = "cf404e1a-455b-4a87-a74e-ca81a17c6260",
        koreId = "KID-TRF-PAY-20260715-2e63a5708cce00f2",
        amount = 100m,
        currency = "USD",
        beneficiaryAccount = "redacted"
    });
}