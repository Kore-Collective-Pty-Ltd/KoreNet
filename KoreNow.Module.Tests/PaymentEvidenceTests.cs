using System.Net;
using System.Text;
using System.Text.Json.Nodes;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using KoreNow.Module.Controllers;
using KoreNow.Module.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using System.Security.Cryptography;
using Moq;
using Xunit;

namespace KoreNow.Module.Tests;

public sealed class PaymentEvidenceTests
{
    [Fact]
    public async Task ProductionRegistrationResolvesPublisherWithoutShadowingCommonFabric()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Messaging:ServiceBus:NamespaceFqdn"] = "offline-fixture.servicebus.windows.net",
            ["Messaging:EncryptionKey"] = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32)),
            ["KORENOW_EVIDENCE_URL"] = "https://evidence.korenet.cloud/"
        }).Build();
        var commonBus = new Mock<Common.Fabric.Messaging.IMessageBus>().Object;
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(configuration);
        services.AddSingleton(commonBus);
        services.AddSingleton(new Mock<IAuditTrail>().Object);
        services.AddSingleton(new Mock<ILickSigner>().Object);
        services.AddLogging();
        services.AddKoreNowPaymentEvidence(configuration);
        services.AddScoped<IKoreNowService, global::KoreNow.Module.Services.KoreNowService>();
        await using var provider = services.BuildServiceProvider(new ServiceProviderOptions
        {
            ValidateOnBuild = true,
            ValidateScopes = true
        });
        Assert.Same(commonBus, provider.GetRequiredService<Common.Fabric.Messaging.IMessageBus>());
        Assert.Same(provider.GetRequiredService<IEventBus>(), provider.GetRequiredService<IEventPublisher>());
        await using var scope = provider.CreateAsyncScope();
        Assert.IsType<KoreNowPaymentEvidenceService>(
            scope.ServiceProvider.GetRequiredService<IKoreNowPaymentEvidenceService>());
        Assert.IsType<global::KoreNow.Module.Services.KoreNowService>(
            scope.ServiceProvider.GetRequiredService<IKoreNowService>());
        Assert.Equal(new Uri("https://evidence.korenet.cloud/"),
            provider.GetRequiredService<IHttpClientFactory>().CreateClient("KoreNowEvidence").BaseAddress);
    }

    [Theory]
    [InlineData("")]
    [InlineData("${KEY}")]
    [InlineData("#{KEY}")]
    [InlineData("@Microsoft.KeyVault(SecretUri=reference)")]
    [InlineData("https://vault.korenet.cloud/secrets/reference")]
    public void MissingMessagingKeyFailsBeforeApplicationIsReportedReady(string key)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Messaging:ServiceBus:NamespaceFqdn"] = "offline-fixture.servicebus.windows.net",
            ["Messaging:EncryptionKey"] = key
        }).Build();
        Assert.Throws<InvalidOperationException>(() =>
            new ServiceCollection().AddKoreNowPaymentEvidence(configuration));
    }

    private sealed class Handler(HttpStatusCode status, string body) : HttpMessageHandler
    {
        public string? Path { get; private set; }
        public string? CorrelationId { get; private set; }
        public HttpMethod? Method { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Path = request.RequestUri!.AbsolutePath;
            Method = request.Method;
            CorrelationId = request.Headers.GetValues("X-Correlation-Id").Single();
            return Task.FromResult(new HttpResponseMessage(status)
            {
                Content = new StringContent(body, Encoding.UTF8, "application/json")
            });
        }
    }

    private static JsonObject Evidence(bool final = false)
    {
        string[] legs = ["settlementFinal", "bankReceived", "bankAccepted", "bankGlPosted",
            "customerLedgerPosted", "visible", "available", "spendable", "sourceReconciled",
            "destinationReconciled", "endToEndReconciled"];
        var vector = new JsonObject();
        var details = new JsonObject();
        foreach (var leg in legs)
        {
            var state = final || leg == "settlementFinal" ? "PROVEN" : "UNOBSERVED";
            vector[leg] = state;
            details[leg] = new JsonObject
            {
                ["status"] = state,
                ["source"] = state == "PROVEN" ? "fixture.source" : null,
                ["evidenceReference"] = state == "PROVEN" ? "fixture.evidence" : null
            };
        }
        return new JsonObject
        {
            ["paymentId"] = "PAY-1",
            ["convergenceState"] = final ? "DELIVERY_FINAL" : "CONVERGENCE_PENDING",
            ["deliveryFinal"] = final,
            ["deliveryFinalityVector"] = vector,
            ["deliveryFinalityVectorDetail"] = details
        };
    }

    private static KoreNowPaymentEvidenceService Service(Handler handler,
        Mock<IEventPublisher> events, bool configured = true)
    {
        events.Setup(e => e.HealthCheckAsync(It.IsAny<CancellationToken>())).ReturnsAsync(true);
        var client = new HttpClient(handler);
        if (configured)
            client.BaseAddress = new Uri("https://evidence.test/");
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(f => f.CreateClient("KoreNowEvidence")).Returns(client);
        var signer = new Mock<ILickSigner>();
        signer.Setup(s => s.Sign(It.IsAny<string>(), It.IsAny<long>())).Returns("fixture-signature");
        return new KoreNowPaymentEvidenceService(factory.Object, signer.Object,
            new Mock<IAuditTrail>().Object, events.Object,
            NullLogger<KoreNowPaymentEvidenceService>.Instance);
    }

    [Fact]
    public async Task SettlementProofDoesNotInventBankAckOrDelivery()
    {
        var events = new Mock<IEventPublisher>();
        var handler = new Handler(HttpStatusCode.OK, Evidence().ToJsonString());
        var status = await Service(handler, events).GetStatusAsync("PAY-1", "corr");
        Assert.Equal("CONVERGENCE_PENDING", status.Status);
        Assert.Equal("PROVEN", status.SettlementFinal);
        Assert.Equal("UNOBSERVED", status.BankReceived);
        Assert.Equal("UNOBSERVED", status.BankAccepted);
        Assert.Equal("RailSettlement", status.EvidenceClass);
        Assert.Equal("UNVERIFIED", status.BeneficiaryCredit);
        Assert.Equal("corr", status.CorrelationId);
        Assert.Null(status.Amount);
        Assert.Null(status.Currency);
        Assert.Null(status.InitiatedAt);
        Assert.Null(status.CompletedAt);
        Assert.False(status.Evidence!.Value.GetProperty("deliveryFinal").GetBoolean());
        Assert.Equal("/payments/PAY-1/convergence", handler.Path);
        Assert.Equal(HttpMethod.Get, handler.Method);
        Assert.Equal("corr", handler.CorrelationId);
        events.Verify(e => e.PublishAsync(KoreNetTopics.LedgerEvents,
            It.IsAny<KoreNetEvent>(), It.IsAny<CancellationToken>()), Times.Once);
        events.Verify(e => e.PublishAsync(KoreNetTopics.AgentSync,
            It.IsAny<KoreNetEvent>(), It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task CompleteProofPreservesDeliveryFinal()
    {
        var result = await Service(new Handler(HttpStatusCode.OK, Evidence(true).ToJsonString()),
            new Mock<IEventPublisher>()).GetStatusAsync("PAY-1", "corr");
        Assert.Equal("DELIVERY_FINAL", result.Status);
        Assert.Equal("PROVEN", result.BankAccepted);
        // Upstream-reported legs never mint beneficiary credit: with no
        // authenticated evidence fact in the register the credit stays
        // UNVERIFIED and the class caps at DestinationPosting.
        Assert.Equal("DestinationPosting", result.EvidenceClass);
        Assert.Equal("UNVERIFIED", result.BeneficiaryCredit);
    }

    [Theory]
    [InlineData("identity")]
    [InlineData("finality")]
    [InlineData("state")]
    [InlineData("missingLeg")]
    [InlineData("missingReference")]
    [InlineData("invalidJson")]
    public async Task InvalidEvidenceFailsClosedAndRoutesErrors(string fault)
    {
        var evidence = Evidence();
        switch (fault)
        {
            case "identity": evidence["paymentId"] = "OTHER"; break;
            case "finality": evidence["deliveryFinal"] = true; break;
            case "state": evidence["deliveryFinalityVector"]!["bankAccepted"] = "ACK"; break;
            case "missingLeg": evidence["deliveryFinalityVector"]!.AsObject().Remove("visible"); break;
            case "missingReference":
                evidence["deliveryFinalityVectorDetail"]!["settlementFinal"]!["evidenceReference"] = null;
                break;
        }
        var events = new Mock<IEventPublisher>();
        var body = fault == "invalidJson" ? "not json" : evidence.ToJsonString();
        await Assert.ThrowsAnyAsync<Exception>(() =>
            Service(new Handler(HttpStatusCode.OK, body), events).GetStatusAsync("PAY-1", "corr"));
        events.Verify(e => e.PublishAsync(It.Is<KoreNetEvent>(x =>
            x.Topic == "korenet-payment-errors" && x.CorrelationId == "corr"),
            It.IsAny<CancellationToken>()), Times.Once);
        events.Verify(e => e.PublishAsync(It.Is<TeamsNotificationEvent>(x =>
            x.CorrelationId == "corr"), It.IsAny<CancellationToken>()), Times.Once);
    }

    [Theory]
    [InlineData(404)]
    [InlineData(503)]
    public async Task MissingOrUnavailableEvidenceDoesNotBecomeSuccess(int status)
    {
        await Assert.ThrowsAsync<HttpRequestException>(() =>
            Service(new Handler((HttpStatusCode)status, "{}"), new Mock<IEventPublisher>())
                .GetStatusAsync("PAY-1", "corr"));
    }

    [Fact]
    public async Task MissingConfigurationFailsClosed()
    {
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Service(new Handler(HttpStatusCode.OK, Evidence().ToJsonString()),
                new Mock<IEventPublisher>(), configured: false).GetStatusAsync("PAY-1", "corr"));
    }

    [Fact]
    public async Task RepeatedEvidenceKeepsTheSameMessageIdentity()
    {
        var events = new Mock<IEventPublisher>();
        var identities = new List<(string Topic, string EventId)>();
        events.Setup(e => e.PublishAsync(It.IsAny<string>(), It.IsAny<KoreNetEvent>(),
            It.IsAny<CancellationToken>()))
            .Callback<string, KoreNetEvent, CancellationToken>((topic, message, _) =>
            {
                Assert.Equal(topic, message.Topic);
                identities.Add((topic, message.EventId));
            })
            .Returns(Task.CompletedTask);
        var service = Service(new Handler(HttpStatusCode.OK, Evidence().ToJsonString()), events);
        await service.GetStatusAsync("PAY-1", "corr-1");
        await service.GetStatusAsync("PAY-1", "corr-2");
        Assert.Equal(identities[0], identities[2]);
        Assert.Equal(identities[1], identities[3]);
    }

    [Fact]
    public async Task UnavailableEventTransportFailsClosed()
    {
        var events = new Mock<IEventPublisher>();
        var service = Service(new Handler(HttpStatusCode.OK, Evidence().ToJsonString()), events);
        events.Setup(e => e.HealthCheckAsync(It.IsAny<CancellationToken>())).ReturnsAsync(false);
        await Assert.ThrowsAsync<InvalidOperationException>(() => service.GetStatusAsync("PAY-1", "corr"));
    }

    [Fact]
    public async Task ControllerRejectsUnsignedReadBeforeQueryingEvidence()
    {
        var evidence = new Mock<IKoreNowPaymentEvidenceService>();
        var controller = new PaymentEvidenceController(evidence.Object,
            new LickRequestAuth(new Mock<ILickSigner>().Object, new Mock<IAuditTrail>().Object))
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() }
        };
        Assert.IsType<UnauthorizedObjectResult>(await controller.GetStatus("PAY-1", CancellationToken.None));
        evidence.Verify(e => e.GetStatusAsync(It.IsAny<string>(), It.IsAny<string>(),
            It.IsAny<CancellationToken>()), Times.Never);
    }
}
