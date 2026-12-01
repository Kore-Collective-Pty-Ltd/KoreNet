using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Common.Fabric.Tests.Messaging
{
    public class MessageIdForwardingTests
    {
        private static readonly object Envelope = new { CorrelationId = "c-1", KoreId = "k-1" };

        public static IEnumerable<object[]> Decorators()
        {
            yield return new object[] { (Func<IMessageBus, IMessageBus>)(inner => new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance, CorrelationEnforcementMode.Enforce)) };
            yield return new object[] { (Func<IMessageBus, IMessageBus>)(inner => new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance, KoreIdEnforcementMode.Warn)) };
            yield return new object[] { (Func<IMessageBus, IMessageBus>)(inner => new EventHubMirroringMessageBus(
                inner, new NoopKoreEventHubPublisher(), NullLogger<EventHubMirroringMessageBus>.Instance)) };
        }

        [Theory]
        [MemberData(nameof(Decorators))]
        public async Task Decorator_ForwardsCallerMessageId(Func<IMessageBus, IMessageBus> wrap)
        {
            var inner = new IdRecordingBus();
            await wrap(inner).PublishAsync("wise.transfer.state_change", Envelope, "wise:d-1");
            Assert.Equal(new string?[] { "wise:d-1" }, inner.MessageIds);
        }

        [Theory]
        [MemberData(nameof(Decorators))]
        public async Task Decorator_TwoArgPublish_DoesNotInventMessageId(Func<IMessageBus, IMessageBus> wrap)
        {
            var inner = new IdRecordingBus();
            await wrap(inner).PublishAsync("settlement-events", Envelope);
            Assert.Equal(new string?[] { null }, inner.MessageIds);
        }

        [Fact]
        public async Task StackedDecorators_ForwardCallerMessageId()
        {
            var inner = new IdRecordingBus();
            IMessageBus bus = new EventHubMirroringMessageBus(
                new KoreIdEnforcingMessageBus(
                    new CorrelationEnforcingMessageBus(inner, NullLogger<CorrelationEnforcingMessageBus>.Instance),
                    NullLogger<KoreIdEnforcingMessageBus>.Instance),
                new NoopKoreEventHubPublisher(),
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await bus.PublishAsync("wise.webhook.exception", Envelope, "wise-exception:abc");
            Assert.Equal(new string?[] { "wise-exception:abc" }, inner.MessageIds);
        }

        private sealed class IdRecordingBus : IMessageBus
        {
            public List<string?> MessageIds { get; } = new();
            public Task PublishAsync<T>(string topic, T message) { MessageIds.Add(null); return Task.CompletedTask; }
            public Task PublishAsync<T>(string topic, T message, string messageId) { MessageIds.Add(messageId); return Task.CompletedTask; }
            public Task<T?> RequestAsync<T>(string topic, object request) where T : class => Task.FromResult<T?>(null);
            public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => Task.CompletedTask;
            public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) => Task.CompletedTask;
            public Task PublishVaultOperationAsync(string vaultId, string operation, object data) => Task.CompletedTask;
            public Task PublishSecurityEventAsync(string eventType, object data) => Task.CompletedTask;
        }
    }
}
