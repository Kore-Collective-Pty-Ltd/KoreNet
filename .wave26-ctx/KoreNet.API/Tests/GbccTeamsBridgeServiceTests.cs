using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using KoreNet.API.Services;
using KoreNet.Common.Constants;
using KoreNet.Shared.Teams.DTOs;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public class GbccTeamsBridgeServiceTests
{
    [Fact]
    public async Task StartAsync_WhenGbccEmergencyEventIsReceived_PublishesTeamsEnvelope()
    {
        var bus = new FakeMessageBus();
        var service = new GbccTeamsBridgeService(bus, NullLogger<GbccTeamsBridgeService>.Instance);

        using var cts = new CancellationTokenSource();
        await service.StartAsync(cts.Token);
        await bus.WaitForSubscriptionAsync("gbcc-emergency-events", TimeSpan.FromSeconds(2));

        var payload = JsonDocument.Parse(
            """
            {
              "EventType": "EMERGENCY_HOLD_ACTIVATED",
              "HoldId": "HOLD-999",
              "Reason": "Containment",
              "Scope": "SYSTEM",
              "Timestamp": "2026-04-25T13:00:00Z"
            }
            """).RootElement;

        await bus.DeliverAsync("gbcc-emergency-events", payload);
        Assert.Contains(bus.PublishedEvents, published =>
            published.Topic == TeamsConstants.ServiceBusTopics.TeamsEvents &&
            published.Message is KoreNetEventDto dto &&
            dto.EventType == TeamsConstants.EventTypes.GbccEmergencyHoldActivated &&
            dto.Tags["channel"] == TeamsConstants.ChannelCategories.Gbcc &&
            dto.Trn == "HOLD-999");

        await service.StopAsync(CancellationToken.None);
    }

    private sealed class FakeMessageBus : IMessageBus
    {
        private readonly Dictionary<string, Func<object, Task>> _subscriptions = new(StringComparer.OrdinalIgnoreCase);

        public List<(string Topic, object Message)> PublishedEvents { get; } = new();

        public Task PublishAsync<T>(string topic, T message)
        {
            PublishedEvents.Add((topic, message!));
            return Task.CompletedTask;
        }

        public Task<T?> RequestAsync<T>(string topic, object request) where T : class
            => Task.FromResult<T?>(null);

        public Task SubscribeAsync<T>(string topic, Func<T, Task> handler)
        {
            _subscriptions[topic] = message => handler((T)message);
            return Task.CompletedTask;
        }
        public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) => SubscribeAsync(topic, handler);

        public Task PublishVaultOperationAsync(string vaultId, string operation, object data)
            => Task.CompletedTask;

        public Task PublishSecurityEventAsync(string eventType, object data)
            => Task.CompletedTask;

        public Task DeliverAsync<T>(string topic, T message)
        {
            if (!_subscriptions.TryGetValue(topic, out var handler))
            {
                throw new InvalidOperationException($"No subscription registered for {topic}");
            }

            return handler(message!);
        }

        public async Task WaitForSubscriptionAsync(string topic, TimeSpan timeout)
        {
            var deadline = DateTime.UtcNow + timeout;
            while (!_subscriptions.ContainsKey(topic))
            {
                if (DateTime.UtcNow >= deadline)
                {
                    throw new TimeoutException($"Subscription was not registered for topic '{topic}' within {timeout}.");
                }

                await Task.Delay(25);
            }
        }
    }
}