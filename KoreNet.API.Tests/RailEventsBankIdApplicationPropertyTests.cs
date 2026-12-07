using System.Text.Json;
using KoreNet.API.Messaging;
using KoreNet.API.Workers.Rails;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// rail-events messages must carry a plain broker-visible <c>bankId</c> application property
/// (trimmed, upper-invariant body bankId) so per-bank <c>&lt;slug&gt;-ledger-sync</c>
/// subscriptions can use SQL filters <c>bankId = '&lt;KEY&gt;'</c>.
/// </summary>
public sealed class RailEventsBankIdApplicationPropertyTests
{
    [Theory]
    [InlineData("SBZAZAJJ", "SBZAZAJJ")]
    [InlineData("sbzazajj", "SBZAZAJJ")]
    [InlineData("  CekoSkbx \t", "CEKOSKBX")]
    public void RailEventsApplicationProperties_CarryTrimmedUpperCaseBankId(string bankId, string expected)
    {
        var properties = UniversalSettlementRailProvider.BuildRailEventsApplicationProperties(bankId);

        Assert.NotNull(properties);
        var entry = Assert.Single(properties!);
        Assert.Equal("bankId", entry.Key);
        Assert.Equal(expected, Assert.IsType<string>(entry.Value));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    public void RailEventsApplicationProperties_AbsentWhenBankIdEmpty(string? bankId)
    {
        Assert.Null(UniversalSettlementRailProvider.BuildRailEventsApplicationProperties(bankId));
    }

    [Fact]
    public void BuildMessage_ExistingOverloadPath_UnchangedEnvelope()
    {
        var payload = new { bankId = "sbzazajj", correlationId = "corr-1", causationId = "cause-1" };

        var message = ServiceBusEventPublisher.BuildMessage("rail-events", payload, applicationProperties: null);

        Assert.Equal("rail-events", message.Subject);
        Assert.Equal("application/json", message.ContentType);
        Assert.StartsWith("ID-", message.MessageId);
        Assert.Equal("corr-1", message.CorrelationId);
        // The PUB-05 audit envelope (minted since 31c9c80023) always stamps actorId/auditId/receiptId
        // alongside correlationId/schemaVersion; causationId rides along when the payload carries it.
        Assert.Equal(
            new[] { "actorId", "auditId", "causationId", "correlationId", "receiptId", "schemaVersion" },
            message.ApplicationProperties.Keys.OrderBy(k => k, StringComparer.Ordinal).ToArray());
        Assert.False(message.ApplicationProperties.ContainsKey("bankId"));
        Assert.Equal(JsonSerializer.Serialize(payload), message.Body.ToString());
    }

    [Fact]
    public void BuildMessage_WithBankIdProperty_StampsPlainPropertyAndKeepsEnvelope()
    {
        var payload = new { bankId = " sbzazajj ", correlationId = "corr-2", causationId = "cause-2" };
        var properties = UniversalSettlementRailProvider.BuildRailEventsApplicationProperties(payload.bankId)!;

        var message = ServiceBusEventPublisher.BuildMessage("rail-events", payload, properties);

        Assert.Equal("SBZAZAJJ", message.ApplicationProperties["bankId"]);
        Assert.Equal("corr-2", message.ApplicationProperties["correlationId"]);
        Assert.Equal("cause-2", message.ApplicationProperties["causationId"]);
        Assert.Equal("1.0", message.ApplicationProperties["schemaVersion"]);
        Assert.Equal("corr-2", message.CorrelationId);
        Assert.Equal("rail-events", message.Subject);
        // Body is untouched: plain JSON, original (un-normalised) bankId.
        Assert.Equal(JsonSerializer.Serialize(payload), message.Body.ToString());
    }

    [Fact]
    public void BuildMessage_CallerCannotOverrideEnvelopeManagedProperties()
    {
        var payload = new { correlationId = "corr-3" };
        var properties = new Dictionary<string, object>
        {
            ["correlationId"] = "spoofed",
            ["schemaVersion"] = "9.9",
            ["bankId"] = "ABC",
        };

        var message = ServiceBusEventPublisher.BuildMessage("rail-events", payload, properties, NullLogger.Instance);

        Assert.Equal("corr-3", message.ApplicationProperties["correlationId"]);
        Assert.Equal("1.0", message.ApplicationProperties["schemaVersion"]);
        Assert.Equal("ABC", message.ApplicationProperties["bankId"]);
    }

    [Fact]
    public void BuildMessage_RejectsNullPropertyValue()
    {
        var properties = new Dictionary<string, object> { ["bankId"] = null! };

        Assert.Throws<ArgumentException>(() =>
            ServiceBusEventPublisher.BuildMessage("rail-events", new { }, properties));
    }

    [Fact]
    public async Task Failover_NewOverload_ForwardsApplicationPropertiesToProvider()
    {
        var provider = new Mock<IEventPublisher>(MockBehavior.Strict);
        IReadOnlyDictionary<string, object> properties = new Dictionary<string, object> { ["bankId"] = "SBZAZAJJ" };
        var payload = new { bankId = "sbzazajj" };
        provider.Setup(p => p.HealthAsync(It.IsAny<CancellationToken>())).ReturnsAsync(true);
        provider.Setup(p => p.PublishAsync("rail-events", payload, properties, It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);

        var failover = new FailoverEventPublisher(NullLogger<FailoverEventPublisher>.Instance, new[] { provider.Object });
        await failover.PublishAsync("rail-events", payload, properties);

        provider.Verify(p => p.PublishAsync("rail-events", payload, properties, It.IsAny<CancellationToken>()), Times.Once);
        provider.Verify(p => p.PublishAsync(It.IsAny<string>(), It.IsAny<object>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task Failover_ExistingOverload_Unchanged()
    {
        var provider = new Mock<IEventPublisher>(MockBehavior.Strict);
        var payload = new { bankId = "sbzazajj" };
        provider.Setup(p => p.HealthAsync(It.IsAny<CancellationToken>())).ReturnsAsync(true);
        provider.Setup(p => p.PublishAsync("rail-events", payload, It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);

        var failover = new FailoverEventPublisher(NullLogger<FailoverEventPublisher>.Instance, new[] { provider.Object });
        await failover.PublishAsync("rail-events", payload);

        provider.Verify(p => p.PublishAsync("rail-events", payload, It.IsAny<CancellationToken>()), Times.Once);
        provider.Verify(p => p.PublishAsync(
            It.IsAny<string>(), It.IsAny<object>(),
            It.IsAny<IReadOnlyDictionary<string, object>>(), It.IsAny<CancellationToken>()), Times.Never);
    }
}
