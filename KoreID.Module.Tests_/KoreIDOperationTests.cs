using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using KoreID.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreID.Module.Tests;

public sealed class KoreIDOperationTests
{
    private static KoreIDService Service(IKoreIdEntanglementService? pairings = null,
        IKoreIdEntanglementStore? store = null) => new(
        NullLogger<KoreIDService>.Instance, Mock.Of<IAuditTrail>(), Mock.Of<IStructuredLogger>(),
        new Common.Fabric.Services.KoreIdService(), pairings ?? Mock.Of<IKoreIdEntanglementService>(),
        store ?? Mock.Of<IKoreIdEntanglementStore>(), Mock.Of<IMessageBus>());

    [Fact]
    public async Task LengthOnlyIdentifierDoesNotValidate()
    {
        Assert.False(await Service().ValidateKoreIDAsync(new string('x', 34)));
        Assert.True(await Service().ValidateKoreIDAsync("KORE-ENT-ABCDEF01-2345"));
    }

    [Fact]
    public async Task UnknownOperationCannotReportSuccess()
    {
        var result = await Service().ProcessAsync(new("invented-operation", new() { ["correlationId"] = "test-correlation" }));
        Assert.False(result.Success);
        Assert.Equal("Unsupported KoreID operation", result.Message);
    }

    [Fact]
    public async Task ReadRequiresCorrelation()
    {
        var result = await Service().ProcessAsync(new("validate-format", new() { ["koreId"] = "KORE-ENT-ABCDEF01-2345" }));
        Assert.False(result.Success);
    }

    [Fact]
    public async Task FormatOperationSupportsJsonParametersWithoutClaimingRegistryValidity()
    {
        var result = await Service().ProcessAsync(new("validate-format", new()
        {
            ["correlationId"] = JsonSerializer.SerializeToElement("test-correlation"),
            ["koreId"] = JsonSerializer.SerializeToElement("KORE-ENT-ABCDEF01-2345"),
        }));
        Assert.True(result.Success);
        Assert.Equal(true, result.Data["valid"]);
        Assert.Equal("format-only", result.Data["validationScope"]);
    }

    [Fact]
    public async Task PairingLookupNeverReturnsToken()
    {
        var pairings = new Mock<IKoreIdEntanglementService>();
        pairings.Setup(value => value.GetEntanglementAsync("pairing", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new KoreIdEntanglementRecord("pairing", "entity-a", "entity-b", "test",
                "nonce-must-not-leak", "token-must-not-leak", DateTimeOffset.UtcNow, false, null, null));
        var result = await Service(pairings.Object).ProcessAsync(new("get-pairing", new()
        {
            ["correlationId"] = "test-correlation", ["pairingId"] = "pairing",
        }));
        Assert.True(result.Success);
        var json = JsonSerializer.Serialize(result.Data);
        Assert.DoesNotContain("token-must-not-leak", json);
        Assert.DoesNotContain("nonce-must-not-leak", json);
    }

    [Fact]
    public async Task FailedStorageProbeCannotReportHealthy()
    {
        var store = new Mock<IKoreIdEntanglementStore>();
        store.Setup(value => value.CheckReadyAsync(It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("Unavailable"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => Service(store: store.Object).GetHealthAsync());
    }

    [Fact]
    public void LegacyDiagnosticRoutesDoNotFabricateCapabilities()
    {
        var source = File.ReadAllText(Path.GetFullPath(Path.Combine(AppContext.BaseDirectory,
            "../../../../KoreID.Module/Program.cs")));
        Assert.DoesNotContain("postQuantumCryptography = true", source);
        Assert.DoesNotContain("crossModuleIntegration = true", source);
        Assert.DoesNotContain("quantumSignatures = true", source);
        Assert.Contains("Results.Redirect(\"/health/ready\")", source);
    }

    [Fact]
    public async Task StrictTransportEncryptsAndReusesEventIdentity()
    {
        var client = new Mock<ServiceBusClient>();
        var sender = new Mock<ServiceBusSender>();
        var encryption = new Mock<IEncryptionService>();
        client.Setup(value => value.CreateSender("koreid-events")).Returns(sender.Object);
        sender.SetupGet(value => value.EntityPath).Returns("koreid-events");
        encryption.Setup(value => value.EncryptAsync(It.IsAny<string>())).ReturnsAsync("encrypted-test-body");
        var messages = new List<ServiceBusMessage>();
        sender.Setup(value => value.SendMessageAsync(It.IsAny<ServiceBusMessage>(), It.IsAny<CancellationToken>()))
            .Callback<ServiceBusMessage, CancellationToken>((message, _) => messages.Add(message))
            .Returns(Task.CompletedTask);
        await using var transport = new KoreIdEventTransport(client.Object, "koreid-events", encryption.Object);
        var envelope = KoreIdEventEnvelope<JsonElement>.Create("sender-koreid", "relationship.created",
            "correlation-test", JsonSerializer.SerializeToElement(new { entity = "test-entity" }));
        await transport.SendAsync(envelope, CancellationToken.None);
        await transport.SendAsync(envelope, CancellationToken.None);
        Assert.Equal(2, messages.Count);
        Assert.All(messages, message =>
        {
            Assert.Equal(envelope.KoreId, message.MessageId);
            Assert.Equal(envelope.CorrelationId, message.CorrelationId);
            Assert.Equal("encrypted-test-body", message.Body.ToString());
            Assert.Equal("relationship.created", message.ApplicationProperties["eventType"]);
        });
    }

    [Fact]
    public async Task StrictTransportNeverSuppressesMissingTopic()
    {
        var client = new Mock<ServiceBusClient>();
        var sender = new Mock<ServiceBusSender>();
        var encryption = new Mock<IEncryptionService>();
        client.Setup(value => value.CreateSender("koreid-events")).Returns(sender.Object);
        encryption.Setup(value => value.EncryptAsync(It.IsAny<string>())).ReturnsAsync("encrypted");
        sender.Setup(value => value.SendMessageAsync(It.IsAny<ServiceBusMessage>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new ServiceBusException("missing topic", ServiceBusFailureReason.MessagingEntityNotFound));
        await using var transport = new KoreIdEventTransport(client.Object, "koreid-events", encryption.Object);
        var envelope = KoreIdEventEnvelope<JsonElement>.Create("sender-koreid", "relationship.created",
            "correlation-test", JsonSerializer.SerializeToElement(new { entity = "test" }));
        await Assert.ThrowsAsync<ServiceBusException>(() => transport.SendAsync(envelope, CancellationToken.None));
    }
}