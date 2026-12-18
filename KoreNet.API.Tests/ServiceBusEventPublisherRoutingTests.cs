using KoreNet.API.Messaging;
using Xunit;
using static KoreNet.API.Messaging.ServiceBusEventPublisher;

namespace KoreNet.API.Tests;

/// <summary>
/// rail-events must be published to the Service Bus TOPIC "rail-events" on the signal
/// namespace (korenet-servicebus-premium) with no bond fallback; every other name routes as before.
/// </summary>
public sealed class ServiceBusEventPublisherRoutingTests
{
    private const string DefaultQueue = "korenet-events";

    [Theory]
    [InlineData("rail-events")]
    [InlineData("RAIL-EVENTS")]
    public void RailEvents_ResolvesToRailEventsTopicOnSignalBusOnly(string topic)
    {
        Assert.Equal("rail-events", ResolveDestination(topic, DefaultQueue));
        Assert.Equal(BusSelection.SignalOnly, ResolveBus(topic));
    }

    [Theory]
    // Bond-preferred known topics: unchanged.
    [InlineData("korenet-payment-errors", "korenet-payment-errors", "BondPreferred")]
    [InlineData("sentinel-events", "sentinel-events", "BondPreferred")]
    [InlineData("quest-decision-log", "quest-decision-log", "BondPreferred")]
    // korenet-/quest- prefix pass-through on the signal-preferred client: unchanged.
    [InlineData("korenet-graph-events", "korenet-graph-events", "SignalPreferred")]
    [InlineData("quest-other", "quest-other", "SignalPreferred")]
    // Prefix-normalised queues: unchanged.
    [InlineData("vault.created", "korenet.vault.events", "SignalPreferred")]
    [InlineData("bank.onboarded", "korenet.bank.events", "SignalPreferred")]
    [InlineData("settlement.completed", "korenet.settlement.events", "SignalPreferred")]
    [InlineData("treasury.moved", "treasury.moved", "SignalPreferred")]
    // Default-queue fallback: unchanged (including look-alikes of rail-events).
    [InlineData("payment.events", DefaultQueue, "SignalPreferred")]
    [InlineData("ledger-events", DefaultQueue, "SignalPreferred")]
    [InlineData("rail-events-dlq", DefaultQueue, "SignalPreferred")]
    [InlineData("banking-rail-events", DefaultQueue, "SignalPreferred")]
    public void OtherDestinations_RouteExactlyAsBefore(string topic, string expectedDestination, string expectedBus)
    {
        Assert.Equal(expectedDestination, ResolveDestination(topic, DefaultQueue));
        Assert.Equal(expectedBus, ResolveBus(topic).ToString());
    }
}
