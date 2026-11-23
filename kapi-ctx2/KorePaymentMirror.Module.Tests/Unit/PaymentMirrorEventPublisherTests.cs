using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using FluentAssertions;
using KoreNet.Common.Constants;
using KorePaymentMirror.Module.Events;
using KoreNet.Shared.Teams.DTOs;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KorePaymentMirror.Module.Tests.Unit;

/// <summary>
/// Verifies <see cref="PaymentMirrorEventPublisher"/> fans every lifecycle event out
/// to every fan-out topic (canonical, realtime-broadcast, teams-notifications,
/// fleet-events) on the real <see cref="IMessageBus"/>, and degrades safely when a
/// topic publish fails (audit + log, never throw).
/// </summary>
public class PaymentMirrorEventPublisherTests
{
    private readonly Mock<IMessageBus> _bus = new();
    private readonly Mock<IAuditTrail> _audit = new();
    private readonly Mock<ILogger<PaymentMirrorEventPublisher>> _logger = new();

    private PaymentMirrorEventPublisher Build() =>
        new(_bus.Object, _audit.Object, _logger.Object);

    private static PaymentMirrorMintedEvent SampleMint() => new(
        Uetr: "uetr-1",
        CustomerKoreId: "kore-id-1",
        Recipient: "0xrecipient",
        Asset: "KORESTABLE",
        Amount: 100m,
        Currency: "USD",
        RailName: "SAMOS",
        RailRef: "rail-ref-1",
        TxHashMint: "0xmint",
        ReceiptTokenId: null,
        VaultPaired: true,
        OccurredAt: DateTimeOffset.UtcNow);

    [Fact]
    public async Task PublishAsync_FansOutToAllFourTopics()
    {
        var publisher = Build();
        var evt = SampleMint();

        await publisher.PublishAsync(evt);

        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.CanonicalTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.RealtimeBroadcastTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.TeamsNotificationsTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.FleetEventsTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.TeamsEventsTopic,
            It.Is<KoreNetEventDto>(dto =>
                dto.EventType == TeamsConstants.EventTypes.PaymentMirrorMinted &&
                dto.SourceSystem == "KorePaymentMirror.Module" &&
                dto.Tags["channel"] == TeamsConstants.ChannelCategories.PaymentMirror &&
                dto.Trn == evt.Uetr)), Times.Once);
    }

    [Fact]
    public async Task PublishAsync_WhenTopicPublishFails_AuditsAndContinues()
    {
        _bus.Setup(b => b.PublishAsync(
            PaymentMirrorEventPublisher.RealtimeBroadcastTopic, It.IsAny<PaymentMirrorMintedEvent>()))
            .ThrowsAsync(new InvalidOperationException("service bus offline"));

        var publisher = Build();
        var evt = SampleMint();

        var act = async () => await publisher.PublishAsync(evt);
        await act.Should().NotThrowAsync(
            "publication is best-effort and must never block the on-chain authoritative path");

        _audit.Verify(a => a.LogAsync(
            "KorePaymentMirror.EventPublishFailed",
            It.IsAny<object>()), Times.Once);

        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.CanonicalTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.TeamsNotificationsTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.FleetEventsTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.TeamsEventsTopic,
            It.IsAny<KoreNetEventDto>()), Times.Once);
    }

    [Fact]
    public async Task PublishAsync_WhenTopicAndAuditBothFail_StillDoesNotThrow_AndContinuesRemainingTopics()
    {
        // Regression: audit.LogAsync can throw (e.g. encryption service unavailable). Before the
        // nested try/catch around the audit call, that throw escaped the outer catch, skipped
        // remaining topics, and propagated to callers (MintForPaymentAsync etc.) AFTER on-chain
        // state was already committed. PublishAsync must remain best-effort end-to-end.
        _bus.Setup(b => b.PublishAsync(
            PaymentMirrorEventPublisher.RealtimeBroadcastTopic, It.IsAny<PaymentMirrorMintedEvent>()))
            .ThrowsAsync(new InvalidOperationException("service bus offline"));
        _bus.Setup(b => b.PublishAsync(
            PaymentMirrorEventPublisher.TeamsNotificationsTopic, It.IsAny<PaymentMirrorMintedEvent>()))
            .ThrowsAsync(new InvalidOperationException("teams topic offline"));
        _audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
            .ThrowsAsync(new InvalidOperationException("audit encryption service unavailable"));

        var publisher = Build();
        var evt = SampleMint();

        var act = async () => await publisher.PublishAsync(evt);
        await act.Should().NotThrowAsync(
            "audit failures must never propagate — best-effort contract requires PublishAsync to swallow infra failures");

        // All four topics must still be attempted even though both topic-2 and topic-3 throw and audit also throws.
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.CanonicalTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.RealtimeBroadcastTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.TeamsNotificationsTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.FleetEventsTopic, evt), Times.Once);
        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.TeamsEventsTopic,
            It.IsAny<KoreNetEventDto>()), Times.Once);
    }

    [Fact]
    public async Task PublishAsync_AcceptsEveryEventVariant()
    {
        var publisher = Build();
        var now = DateTimeOffset.UtcNow;

        await publisher.PublishAsync(new PaymentMirrorMintAbortedEvent(
            "uetr-1", "EgressFailed", "TEST", "kore-id-1", "Nacked", now));
        await publisher.PublishAsync(new PaymentMirrorSettledEvent(
            "uetr-1", now, "0xsettle", now));
        await publisher.PublishAsync(new PaymentMirrorRedeemedEvent(
            "uetr-1", 50m, 50m, "ZA-FNB-1", null, "0xredeem", now));
        await publisher.PublishAsync(new PaymentMirrorProceedsCapturedEvent(
            "uetr-1", 50m, "OKX", "0xpool", "USDC", 50m, "benji-ref", "stanchart-ref", "0xproc", now));
        await publisher.PublishAsync(new PaymentMirrorClosedEvent(
            "uetr-1", "0xclose", now));
        await publisher.PublishAsync(new PaymentMirrorPausedEvent(
            "uetr-1", "sentinel-flag", "0xpause", now));

        // 6 events × 5 publishes each = raw fan-out to 4 topics plus a KoreNetEventDto
        // envelope on the Teams events topic.
        _bus.Verify(b => b.PublishAsync(
            It.IsAny<string>(), It.IsAny<It.IsAnyType>()),
            Times.Exactly(30));

        _bus.Verify(b => b.PublishAsync(
            PaymentMirrorEventPublisher.TeamsEventsTopic,
            It.Is<KoreNetEventDto>(dto => dto.Tags["channel"] == TeamsConstants.ChannelCategories.PaymentMirror)),
            Times.Exactly(6));
    }
}
