using System.Security.Cryptography;
using System.Text;
using System.Net;
using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Audit;
using EmiratesIslamicBank.Module.Controllers;
using EmiratesIslamicBank.Module.Models;
using EmiratesIslamicBank.Module.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public class EibWebhookIntegrationTests
{
    private const string TestSecret = "offline-test-webhook-signing-material";

    [Fact]
    public void OperatorActionsRequireAuthenticationAndWebhookUsesItsSignatureBoundary()
    {
        var controller = typeof(EIBDirectSettlementController);
        Assert.NotEmpty(controller.GetCustomAttributes(typeof(AuthorizeAttribute), true));
        Assert.NotEmpty(controller.GetMethod(nameof(EIBDirectSettlementController.HandleWebhook))!
            .GetCustomAttributes(typeof(AllowAnonymousAttribute), true));
        Assert.Empty(controller.GetMethod(nameof(EIBDirectSettlementController.ExecuteDirectSettlement))!
            .GetCustomAttributes(typeof(AllowAnonymousAttribute), true));
        var commandAuthorization = controller.GetMethod(nameof(EIBDirectSettlementController.ExecuteDirectSettlement))!
            .GetCustomAttributes(typeof(AuthorizeAttribute), true).Cast<AuthorizeAttribute>();
        Assert.Contains(commandAuthorization, attribute => attribute.Roles == "settlement.execute");
    }

    private static EIBWebhookService Create(string? secret)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["EIB_WEBHOOK_SECRET"] = secret }).Build();
        return new EIBWebhookService(
            NullLogger<EIBWebhookService>.Instance, Mock.Of<IAuditTrail>(), configuration);
    }

    private static string Sign(string payload, string timestamp)
    {
        return Convert.ToHexString(HMACSHA256.HashData(
            Encoding.UTF8.GetBytes(TestSecret), Encoding.UTF8.GetBytes(payload + timestamp)));
    }

    [Fact]
    public void MissingSecretRejectsWebhookWithoutCloudAccess()
    {
        Assert.False(Create(null).ValidateWebhookSignature("{}", "", ""));
    }

    [Fact]
    public void ValidSignatureUsesExactPayloadAndTimestamp()
    {
        const string payload = "{\"eventType\":\"payment.pending\"}";
        const string timestamp = "2026-10-22T00:00:00Z";
        var signature = Sign(payload, timestamp);
        var service = Create(TestSecret);

        Assert.True(service.ValidateWebhookSignature(payload, signature, timestamp));
        Assert.True(service.ValidateWebhookSignature(payload, signature.ToLowerInvariant(), timestamp));
        Assert.False(service.ValidateWebhookSignature(payload + " ", signature, timestamp));
        Assert.False(service.ValidateWebhookSignature(payload, signature, timestamp + " "));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("not-hex")]
    [InlineData("00")]
    public void MalformedSignatureIsRejected(string? signature)
    {
        Assert.False(Create(TestSecret).ValidateWebhookSignature("{}", signature!, "timestamp"));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" ")]
    public void MissingTimestampIsRejectedEvenWithMatchingHmac(string? timestamp)
    {
        Assert.False(Create(TestSecret).ValidateWebhookSignature(
            "{}", Sign("{}", timestamp ?? ""), timestamp!));
    }

    private static (EIBDirectSettlementController Controller, Mock<IEIBWebhookService> Webhook)
        Request(string body, string? signature = null, Mock<IEIBIntegrationEvents>? events = null,
            Mock<IEIBWebhookReplayStore>? replay = null, string? signedTimestamp = null)
    {
        var timestamp = signedTimestamp ?? DateTimeOffset.UtcNow.ToString("O");
        var validator = Create(TestSecret);
        var webhook = new Mock<IEIBWebhookService>();
        webhook.Setup(service => service.ValidateWebhookSignature(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>()))
            .Returns((string payload, string supplied, string time) =>
                validator.ValidateWebhookSignature(payload, supplied, time));
        webhook.Setup(service => service.ProcessWebhookAsync(
                It.IsAny<EIBWebhookPayload>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(true);
        var context = new DefaultHttpContext();
        context.Request.Body = new MemoryStream(Encoding.UTF8.GetBytes(body));
        context.Request.Headers["X-EIB-Signature"] = signature ?? Sign(body, timestamp);
        context.Request.Headers["X-EIB-Timestamp"] = timestamp;
        if (replay is null)
        {
            replay = new Mock<IEIBWebhookReplayStore>();
            replay.Setup(value => value.TryConsumeAsync(It.IsAny<string>(), It.IsAny<TimeSpan>())).ReturnsAsync(true);
        }
        replay.SetupGet(value => value.IsConfigured).Returns(true);
        var controller = new EIBDirectSettlementController(
            NullLogger<EIBDirectSettlementController>.Instance,
            Mock.Of<IEIBDirectSettlementService>(), webhook.Object,
            events?.Object ?? Mock.Of<IEIBIntegrationEvents>(), replay.Object)
        {
            ControllerContext = new ControllerContext { HttpContext = context }
        };
        return (controller, webhook);
    }

    [Fact]
    public async Task SignedCamelCasePayloadReachesProcessorWithValuesIntact()
    {
        const string body = "{\"eventType\":\"payment.pending\",\"transactionId\":\"TEST-ONLY\"}";
        var (controller, webhook) = Request(body);

        Assert.IsType<OkObjectResult>(await controller.HandleWebhook());

        webhook.Verify(service => service.ProcessWebhookAsync(
            It.Is<EIBWebhookPayload>(payload => payload.EventType == "payment.pending"
                && payload.TransactionId == "TEST-ONLY"), It.IsAny<CancellationToken>()), Times.Once);
    }

    [Theory]
    [InlineData("{")]
    [InlineData("null")]
    [InlineData("{}")]
    [InlineData("{\"eventType\":null}")]
    public async Task InvalidSignedPayloadIsBadRequestAndNeverProcessed(string body)
    {
        var (controller, webhook) = Request(body);

        Assert.IsType<BadRequestObjectResult>(await controller.HandleWebhook());

        webhook.Verify(service => service.ProcessWebhookAsync(
            It.IsAny<EIBWebhookPayload>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task InvalidSignatureNeverReachesProcessor()
    {
        var events = new Mock<IEIBIntegrationEvents>();
        var (controller, webhook) = Request("{}", "invalid", events);

        Assert.IsType<UnauthorizedObjectResult>(await controller.HandleWebhook());

        webhook.Verify(service => service.ProcessWebhookAsync(
            It.IsAny<EIBWebhookPayload>(), It.IsAny<CancellationToken>()), Times.Never);
        events.Verify(value => value.RejectAsync("EIB_WEBHOOK_SIGNATURE_REJECTED", "vault"), Times.Once);
    }

    private sealed class ProviderHandler(Func<HttpRequestMessage, HttpResponseMessage> respond)
        : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request, CancellationToken cancellationToken) =>
            Task.FromResult(respond(request));
    }

    private static EIBDirectSettlementService Provider(
        HttpClient client, string? endpoint = "https://provider.example.invalid")
    {
        var factory = new Mock<IHttpClientFactory>(MockBehavior.Strict);
        factory.Setup(value => value.CreateClient("EmiratesIslamicBank")).Returns(client);
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?>
            {
                ["EIB_FLEXCUBE_ENDPOINT"] = endpoint,
                ["EIB_PAYMENT_ENDPOINT"] = endpoint,
                ["EIB_FLEXCUBE_API_KEY"] = "offline-test-provider-key",
                ["EIB_PAYMENT_API_KEY"] = "offline-test-provider-key"
            }).Build();
        return new EIBDirectSettlementService(
            NullLogger<EIBDirectSettlementService>.Instance, factory.Object,
            Mock.Of<IAuditTrail>(), configuration);
    }

    [Theory]
    [InlineData(EIBTransferType.DirectTransfer)]
    [InlineData(EIBTransferType.InternalTransfer)]
    [InlineData(EIBTransferType.SwiftMT103)]
    [InlineData(EIBTransferType.SwiftMT202)]
    [InlineData(EIBTransferType.UaeIps)]
    [InlineData(EIBTransferType.WpsPayment)]
    public async Task FakeProviderTransfersUseProfileBicAndCamelCaseResponse(EIBTransferType type)
    {
        using var client = new HttpClient(new ProviderHandler(request =>
        {
            Assert.Equal("MEBLAEAD", Assert.Single(request.Headers.GetValues("X-Bank-Code")));
            Assert.Equal("offline-test-provider-key", Assert.Single(request.Headers.GetValues("X-API-Key")));
            return new HttpResponseMessage(HttpStatusCode.Accepted)
            {
                Content = new StringContent("{\"bankReference\":\"BANK-TEST-ONLY\",\"swiftReference\":\"SWIFT-TEST-ONLY\"}")
            };
        }));

        var result = await Provider(client).ExecuteDirectSettlementAsync(new EIBDirectSettlementRequest
        {
            // Unique payment identity per case: the settlement-truth dedupe
            // guard correctly refuses a second execution of the same
            // transaction id + instruction hash.
            TransactionId = $"TEST-ONLY-{Guid.NewGuid():N}",
            SourceAccountNumber = "TEST-DEBIT",
            DestinationAccountNumber = "TEST-CREDIT",
            Amount = 1m,
            Currency = "AED",
            TransferType = type
        });

        Assert.True(result.Success);
        Assert.Equal("BANK-TEST-ONLY", result.BankReference);
        Assert.Equal(EIBSettlementState.Submitted, result.State);
        Assert.Null(result.SettledAt);
    }

    [Fact]
    public async Task ReadOnlyStatusPreservesProviderReferenceAndState()
    {
        using var client = new HttpClient(new ProviderHandler(request =>
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            Assert.Equal("MEBLAEAD", Assert.Single(request.Headers.GetValues("X-Bank-Code")));
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("{\"bankReference\":\"BANK-TEST-ONLY\",\"status\":\"ACKNOWLEDGED\",\"statusCode\":\"BANK_ACK\"}")
            };
        }));

        var result = await Provider(client).GetSettlementStatusAsync("TEST-ONLY");

        Assert.True(result.Success);
        Assert.Equal("BANK-TEST-ONLY", result.BankReference);
        Assert.Equal("BANK_ACK", result.StatusCode);
        Assert.Equal(EIBSettlementState.Acknowledged, result.State);
    }

    [Theory]
    [InlineData("http://provider.example.invalid")]
    [InlineData("https://user:private-marker@provider.example.invalid")]
    [InlineData("https://provider.example.invalid?private-marker=value")]
    [InlineData("https://provider.example.invalid#private-marker")]
    public void UnsafeProviderEndpointIsRejectedWithoutLeakingValue(string endpoint)
    {
        using var client = new HttpClient();
        var exception = Assert.Throws<InvalidOperationException>(() => Provider(client, endpoint));
        Assert.DoesNotContain("private-marker", exception.Message);
    }

    [Theory]
    [InlineData(EIBTransferType.InternalTransfer, HttpStatusCode.OK, "COMPLETED", EIBSettlementState.Settled)]
    [InlineData(EIBTransferType.UaeIps, HttpStatusCode.OK, "COMPLETED", EIBSettlementState.Settled)]
    [InlineData(EIBTransferType.InternalTransfer, HttpStatusCode.Accepted, "COMPLETED", EIBSettlementState.Submitted)]
    [InlineData(EIBTransferType.UaeIps, HttpStatusCode.Accepted, "COMPLETED", EIBSettlementState.Submitted)]
    [InlineData(EIBTransferType.InternalTransfer, HttpStatusCode.OK, "PENDING", EIBSettlementState.Pending)]
    [InlineData(EIBTransferType.UaeIps, HttpStatusCode.OK, "PENDING", EIBSettlementState.Pending)]
    public async Task SettlementRequiresExplicitProviderConfirmation(
        EIBTransferType type, HttpStatusCode http, string status, EIBSettlementState expected)
    {
        var providerTime = new DateTime(2026, 10, 22, 0, 0, 0, DateTimeKind.Utc);
        using var client = new HttpClient(new ProviderHandler(_ => new HttpResponseMessage(http)
        {
            Content = new StringContent(JsonSerializer.Serialize(new
            {
                bankReference = "BANK-TEST-ONLY",
                status,
                settledAt = providerTime
            }))
        }));
        var result = await Provider(client).ExecuteDirectSettlementAsync(new EIBDirectSettlementRequest
        {
            // Unique payment identity per case (see FakeProviderTransfers test).
            TransactionId = $"TEST-ONLY-{Guid.NewGuid():N}",
            SourceAccountNumber = "TEST-DEBIT",
            DestinationAccountNumber = "TEST-CREDIT",
            Amount = 1m,
            TransferType = type
        });
        Assert.Equal(expected, result.State);
        Assert.Equal(expected == EIBSettlementState.Settled ? providerTime : (DateTime?)null,
            result.SettledAt);
    }

    [Fact]
    public async Task AuditDeliveryFailureDoesNotProcessOrRetryWebhook()
    {
        var events = new Mock<IEIBIntegrationEvents>();
        events.Setup(value => value.RejectAsync(It.IsAny<string>(), It.IsAny<string>()))
            .ThrowsAsync(new EIBEventDeliveryException());
        var (controller, webhook) = Request("{}", "invalid", events);

        await Assert.ThrowsAsync<EIBEventDeliveryException>(() => controller.HandleWebhook());

        events.Verify(value => value.RejectAsync(It.IsAny<string>(), It.IsAny<string>()), Times.Once);
        webhook.Verify(value => value.ProcessWebhookAsync(
            It.IsAny<EIBWebhookPayload>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Theory]
    [InlineData("vault", "korenet-vault-errors")]
    [InlineData("compliance", "korenet-compliance-errors")]
    [InlineData("infrastructure", "korenet-infrastructure-errors")]
    public async Task ErrorPublisherRoutesRedactedCorrelatedEvents(string category, string topic)
    {
        var client = new Mock<ServiceBusClient>();
        var sender = new Mock<ServiceBusSender>();
        ServiceBusMessage? sent = null;
        client.Setup(value => value.CreateSender(topic)).Returns(sender.Object);
        sender.Setup(value => value.SendMessageAsync(It.IsAny<ServiceBusMessage>(), It.IsAny<CancellationToken>()))
            .Callback<ServiceBusMessage, CancellationToken>((message, _) => sent = message)
            .Returns(Task.CompletedTask);
        var context = new DefaultHttpContext();
        context.Request.Headers["X-Correlation-ID"] = Guid.Empty.ToString();
        await using var events = new EIBIntegrationEvents(new ConfigurationBuilder().Build(),
            NullLogger<EIBIntegrationEvents>.Instance,
            new HttpContextAccessor { HttpContext = context }, client.Object);

        await events.RejectAsync("TEST_ONLY_REJECTION", category);

        Assert.NotNull(sent);
        Assert.Equal(Guid.Empty.ToString(), sent.CorrelationId);
        using var payload = JsonDocument.Parse(sent.Body.ToString());
        Assert.Equal("TEST_ONLY_REJECTION", payload.RootElement.GetProperty("error").GetProperty("code").GetString());
        Assert.Equal(category, payload.RootElement.GetProperty("error").GetProperty("category").GetString());
        Assert.False(payload.RootElement.TryGetProperty("payload", out _));
        sender.Verify(value => value.SendMessageAsync(It.IsAny<ServiceBusMessage>(), It.IsAny<CancellationToken>()), Times.Once);
    }

    [Theory]
    [InlineData(false, true, true, 503)]
    [InlineData(true, false, true, 503)]
    [InlineData(true, true, false, 503)]
    [InlineData(true, true, true, 200)]
    public void ReadinessDistinguishesConfigurationFromBankAuthentication(
        bool apis, bool signing, bool publisher, int expected)
    {
        var service = new Mock<IEIBDirectSettlementService>();
        service.SetupGet(value => value.IsConfigured).Returns(apis);
        var webhook = new Mock<IEIBWebhookService>();
        webhook.SetupGet(value => value.IsConfigured).Returns(signing);
        var events = new Mock<IEIBIntegrationEvents>();
        events.SetupGet(value => value.IsConfigured).Returns(publisher);
        var controller = new EIBDirectSettlementController(
            NullLogger<EIBDirectSettlementController>.Instance,
            service.Object, webhook.Object, events.Object, ConfiguredReplayStore());

        var result = Assert.IsType<ObjectResult>(controller.Health());

        Assert.Equal(expected, result.StatusCode);
        using var payload = JsonDocument.Parse(JsonSerializer.Serialize(result.Value));
        Assert.False(payload.RootElement.GetProperty("bankAuthenticationChecked").GetBoolean());
    }

    private static IEIBWebhookReplayStore ConfiguredReplayStore()
    {
        var store = new Mock<IEIBWebhookReplayStore>();
        store.SetupGet(value => value.IsConfigured).Returns(true);
        return store.Object;
    }

    [Theory]
    [InlineData("2000-01-01T00:00:00Z")]
    [InlineData("2999-01-01T00:00:00Z")]
    [InlineData("invalid-timestamp")]
    public async Task StaleOrMalformedSignedWebhookNeverClaimsOrProcesses(string timestamp)
    {
        var replay = new Mock<IEIBWebhookReplayStore>();
        var (controller, webhook) = Request("{\"eventType\":\"payment.pending\"}",
            replay: replay, signedTimestamp: timestamp);

        Assert.IsType<UnauthorizedObjectResult>(await controller.HandleWebhook());

        replay.Verify(value => value.TryConsumeAsync(It.IsAny<string>(), It.IsAny<TimeSpan>()), Times.Never);
        webhook.Verify(value => value.ProcessWebhookAsync(
            It.IsAny<EIBWebhookPayload>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task DuplicateWebhookIsRejectedBeforeProcessing()
    {
        var replay = new Mock<IEIBWebhookReplayStore>();
        replay.Setup(value => value.TryConsumeAsync(It.IsAny<string>(), It.IsAny<TimeSpan>()))
            .ReturnsAsync(false);
        var (controller, webhook) = Request("{\"eventType\":\"payment.pending\",\"transactionId\":\"TEST-ONLY\"}", replay: replay);

        Assert.IsType<ConflictObjectResult>(await controller.HandleWebhook());

        replay.Verify(value => value.TryConsumeAsync(
            It.Is<string>(digest => digest.Length == 64),
            It.Is<TimeSpan>(expiry => expiry > TimeSpan.Zero && expiry <= TimeSpan.FromMinutes(6))), Times.Once);
        webhook.Verify(value => value.ProcessWebhookAsync(
            It.IsAny<EIBWebhookPayload>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ReplayStorageOutageNeverProcessesOrRetries()
    {
        var replay = new Mock<IEIBWebhookReplayStore>();
        replay.Setup(value => value.TryConsumeAsync(It.IsAny<string>(), It.IsAny<TimeSpan>()))
            .ThrowsAsync(new InvalidOperationException("offline-test-store-unavailable"));
        var events = new Mock<IEIBIntegrationEvents>();
        var (controller, webhook) = Request("{\"eventType\":\"payment.pending\",\"transactionId\":\"TEST-ONLY\"}", events: events, replay: replay);

        await Assert.ThrowsAsync<InvalidOperationException>(() => controller.HandleWebhook());

        replay.Verify(value => value.TryConsumeAsync(It.IsAny<string>(), It.IsAny<TimeSpan>()), Times.Once);
        events.Verify(value => value.RejectAsync("EIB_WEBHOOK_PROCESSING_FAILED", "infrastructure"), Times.Once);
        webhook.Verify(value => value.ProcessWebhookAsync(
            It.IsAny<EIBWebhookPayload>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Theory]
    [InlineData("null")]
    [InlineData("[]")]
    [InlineData("{\"success\":false,\"bankReference\":\"TEST-ONLY\"}")]
    [InlineData("{\"success\":true,\"Success\":false}")]
    [InlineData("{\"success\":\"true\"}")]
    [InlineData("{}")]
    [InlineData("{\"status\":\"healthy\"}")]
    [InlineData("{\"bankReference\":null}")]
    [InlineData("{\"bankReference\":\" \"}")]
    [InlineData("{\"bankReference\":\"TEST-ONE\",\"BankReference\":\"TEST-TWO\"}")]
    public async Task SuccessfulHttpCannotPromoteRejectedOrMalformedProviderData(string body)
    {
        using var client = new HttpClient(new ProviderHandler(_ => new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(body)
        }));

        await Assert.ThrowsAsync<InvalidOperationException>(() => Provider(client).GetSettlementStatusAsync("TEST-ONLY"));
    }

    [Fact]
    public async Task ProviderErrorDetailsAreNotReturnedToCaller()
    {
        using var client = new HttpClient(new ProviderHandler(_ => new HttpResponseMessage(HttpStatusCode.BadGateway)
        {
            Content = new StringContent("private-provider-response-marker")
        }));

        var result = await Provider(client).GetSettlementStatusAsync("TEST-ONLY");

        Assert.False(result.Success);
        Assert.DoesNotContain("private-provider-response-marker", JsonSerializer.Serialize(result));
    }

    [Theory]
    [InlineData("{\"eventType\":\"unknown.event\"}")]
    [InlineData("{\"eventType\":\"payment.pending\"}")]
    [InlineData("{\"eventType\":\"payment.completed\",\"transactionId\":\"TEST-ONLY\"}")]
    [InlineData("{\"eventType\":\"payment.completed\",\"transactionId\":\"TEST-ONLY\",\"bankReference\":\"BANK-TEST-ONLY\"}")]
    public async Task IncompleteOrUnsupportedEventIsNotClaimedOrProcessed(string body)
    {
        var replay = new Mock<IEIBWebhookReplayStore>();
        var (controller, webhook) = Request(body, replay: replay);

        Assert.IsType<BadRequestObjectResult>(await controller.HandleWebhook());

        replay.Verify(value => value.TryConsumeAsync(It.IsAny<string>(), It.IsAny<TimeSpan>()), Times.Never);
        webhook.Verify(value => value.ProcessWebhookAsync(
            It.IsAny<EIBWebhookPayload>(), It.IsAny<CancellationToken>()), Times.Never);
    }
}
