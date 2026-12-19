using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Fabric.Data.Data.Models;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class TreasuryWebhookAuthenticationTests
{
    [Theory]
    [InlineData("", "matching")]
    [InlineData("   ", "matching")]
    [InlineData("test-only-webhook-key", "missing")]
    [InlineData("test-only-webhook-key", "invalid")]
    [InlineData("test-only-webhook-key", "tampered")]
    public async Task RejectedCallbacksNeverReachFinancialServices(string key, string mode)
    {
        var transfers = new Mock<ITreasuryTransferService>(MockBehavior.Strict);
        var reservations = new Mock<ITreasuryReservationService>(MockBehavior.Strict);
        var controller = CreateController(key, transfers, reservations);
        var payload = new TreasuryWebhookPayload { TransferId = "synthetic-transfer", Status = "success" };
        var signature = Sign(payload, key);
        if (mode == "invalid") signature = "invalid-base64";
        if (mode == "tampered") signature = Sign(payload, "different-test-only-key");
        if (mode != "missing") controller.Request.Headers["X-Treasury-Signature"] = signature;

        Assert.IsType<UnauthorizedObjectResult>(await controller.HandleWebhook(payload));
        transfers.VerifyNoOtherCalls();
        reservations.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task ValidSignaturePreservesExistingCallbackFormat()
    {
        const string key = "test-only-webhook-key";
        var transfers = new Mock<ITreasuryTransferService>(MockBehavior.Strict);
        var reservations = new Mock<ITreasuryReservationService>(MockBehavior.Strict);
        var controller = CreateController(key, transfers, reservations);
        var payload = new TreasuryWebhookPayload { TransferId = "synthetic-transfer", Status = "success" };
        var transfer = new TreasuryTransfer { ReservationId = "synthetic-reservation" };
        transfers.Setup(service => service.GetTransferAsync(payload.TransferId)).ReturnsAsync(transfer);
        transfers.Setup(service => service.UpdateTransferStatusAsync(payload.TransferId, payload.Status, payload.ProviderReference, null))
            .ReturnsAsync(transfer);
        reservations.Setup(service => service.CommitReservationAsync(transfer.ReservationId))
            .ReturnsAsync(new TreasuryReservation());
        controller.Request.Headers["X-Treasury-Signature"] = Sign(payload, key);
        // The verifier signs the raw request body — the test must supply the
        // exact bytes it signed, same as a real sender.
        controller.Request.Body = new System.IO.MemoryStream(
            Encoding.UTF8.GetBytes(JsonSerializer.Serialize(payload)));

        Assert.IsType<OkObjectResult>(await controller.HandleWebhook(payload));
        transfers.Verify(service => service.GetTransferAsync(payload.TransferId), Times.Once);
        transfers.Verify(service => service.UpdateTransferStatusAsync(payload.TransferId, payload.Status, payload.ProviderReference, null), Times.Once);
        reservations.Verify(service => service.CommitReservationAsync(transfer.ReservationId), Times.Once);
        transfers.VerifyNoOtherCalls();
        reservations.VerifyNoOtherCalls();
    }

    private static string Sign(TreasuryWebhookPayload payload, string key) =>
        Convert.ToBase64String(HMACSHA256.HashData(Encoding.UTF8.GetBytes(key),
            Encoding.UTF8.GetBytes(JsonSerializer.Serialize(payload))));

    private static TreasuryWebhookController CreateController(string key,
        Mock<ITreasuryTransferService> transfers, Mock<ITreasuryReservationService> reservations)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["Treasury:WebhookSecret"] = key }).Build();
        var audit = new Mock<IAuditTrail>();
        audit.Setup(service => service.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        return new TreasuryWebhookController(transfers.Object, reservations.Object, audit.Object,
            configuration, Mock.Of<IUniversalLickService>(), Mock.Of<IUniversalVisibilityService>())
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() }
        };
    }
}