using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Common.Fabric.Tests.Messaging
{
    public class KoreIdEnforcingMessageBusTests
    {
        [Fact]
        public async Task Warn_PublishesEvenWithoutKoreId()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Warn);

            await sut.PublishAsync("settlement-events", new { Amount = 100 });

            Assert.Single(inner.PublishedTopics); // non-breaking: still published
        }

        [Fact]
        public async Task Enforce_FailsClosedWhenKoreIdMissing()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce);

            await Assert.ThrowsAsync<InvalidOperationException>(
                () => sut.PublishAsync("settlement-events", new { Amount = 100 }));

            Assert.Empty(inner.PublishedTopics); // never published the KoreID-less envelope
        }

        [Fact]
        public async Task Enforce_PublishesWhenKoreIdPresent()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce);

            await sut.PublishAsync("settlement-events",
                new KoreIdEnvelope { KoreId = "KID-123", Body = "settle" });

            Assert.Single(inner.PublishedTopics);
            Assert.Equal("settlement-events", inner.PublishedTopics[0]);
        }

        [Fact]
        public async Task Enforce_TreatsWhitespaceKoreIdAsMissing()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce);

            await Assert.ThrowsAsync<InvalidOperationException>(
                () => sut.PublishAsync("settlement-events",
                    new KoreIdEnvelope { KoreId = "   ", Body = "x" }));

            Assert.Empty(inner.PublishedTopics);
        }

        [Fact]
        public async Task Enforce_AcceptsLowerCaseKoreIdField()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce);

            await sut.PublishAsync("ops-events", new { koreId = "KID-lower", body = "x" });

            Assert.Single(inner.PublishedTopics);
        }

        [Fact]
        public async Task Enforce_AcceptsUpperCaseKoreIDField()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce);

            await sut.PublishAsync("ops-events", new { KoreID = "KID-upper", body = "x" });

            Assert.Single(inner.PublishedTopics);
        }

        [Fact]
        public async Task Off_NeverChecksAndAlwaysPassesThrough()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Off);

            await sut.PublishAsync("settlement-events", new { Amount = 100 });

            Assert.Single(inner.PublishedTopics);
        }

        [Fact]
        public async Task VaultAndSecurityPassThrough()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce);

            await sut.PublishVaultOperationAsync("vault-1", "unlock", new { who = "ops" });
            await sut.PublishSecurityEventAsync("TAMPER", new { severity = "HIGH" });

            Assert.Single(inner.VaultOperations);
            Assert.Single(inner.SecurityEventTypes);
        }

        [Fact]
        public async Task ComposesWithCorrelationEnforcement_RequiresBothIds()
        {
            var inner = new RecordingMessageBus();
            // Stack both decorators: KoreID enforcer wraps the correlation enforcer.
            var correlation = new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance,
                CorrelationEnforcementMode.Enforce);
            var sut = new KoreIdEnforcingMessageBus(
                correlation, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce);

            // Missing KoreID -> rejected by outer decorator.
            await Assert.ThrowsAsync<InvalidOperationException>(
                () => sut.PublishAsync("settlement-events", new { CorrelationId = "COR-1", Amount = 1 }));
            Assert.Empty(inner.PublishedTopics);

            // Has KoreID but missing correlationId -> rejected by inner decorator.
            await Assert.ThrowsAsync<InvalidOperationException>(
                () => sut.PublishAsync("settlement-events", new { KoreId = "KID-1", Amount = 1 }));
            Assert.Empty(inner.PublishedTopics);

            // Both present -> published.
            await sut.PublishAsync("settlement-events",
                new { CorrelationId = "COR-1", KoreId = "KID-1", Amount = 1 });
            Assert.Single(inner.PublishedTopics);
        }

        [Fact]
        public async Task RequirePredecessor_Enforce_FailsClosedWhenSenderKoreIdMissing()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce, requirePredecessor: true);

            // Has its own KoreID but no sender/predecessor -> lineage broken -> rejected.
            await Assert.ThrowsAsync<InvalidOperationException>(
                () => sut.PublishAsync("settlement-events", new { KoreId = "KID-MSG-1", Amount = 1 }));

            Assert.Empty(inner.PublishedTopics);
        }

        [Fact]
        public async Task RequirePredecessor_Enforce_PublishesWhenBothKoreIdAndSenderPresent()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce, requirePredecessor: true);

            await sut.PublishAsync("settlement-events",
                new { KoreId = "KID-MSG-1", SenderKoreId = "KID-MODULE-koreops", Amount = 1 });

            Assert.Single(inner.PublishedTopics);
        }

        [Fact]
        public async Task RequirePredecessor_False_DoesNotRequireSender()
        {
            var inner = new RecordingMessageBus();
            var sut = new KoreIdEnforcingMessageBus(
                inner, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce, requirePredecessor: false);

            // KoreID present, no sender — allowed because predecessor not required.
            await sut.PublishAsync("settlement-events", new { KoreId = "KID-MSG-1", Amount = 1 });

            Assert.Single(inner.PublishedTopics);
        }

        [Fact]
        public async Task CanonicalEnvelope_SatisfiesFullEnforcement()
        {
            var inner = new RecordingMessageBus();
            var correlation = new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance,
                CorrelationEnforcementMode.Enforce);
            var sut = new KoreIdEnforcingMessageBus(
                correlation, NullLogger<KoreIdEnforcingMessageBus>.Instance,
                KoreIdEnforcementMode.Enforce, requirePredecessor: true);

            var envelope = KoreIdEventEnvelope<object>.Create(
                senderKoreId: "KID-MODULE-koreops",
                eventType: "settlement.forced.completed",
                correlationId: "COR-42",
                payload: new { Amount = 100 });

            // Message KoreID is generated, predecessor recorded, correlation present.
            Assert.StartsWith("KID-MSG-", envelope.KoreId);
            Assert.Equal("KID-MODULE-koreops", envelope.SenderKoreId);

            await sut.PublishAsync("settlement-events", envelope);
            Assert.Single(inner.PublishedTopics);
        }

        [Fact]
        public void CanonicalEnvelope_Create_RejectsMissingPredecessor()
        {
            Assert.Throws<ArgumentException>(() =>
                KoreIdEventEnvelope<object>.Create(
                    senderKoreId: "   ",
                    eventType: "x",
                    correlationId: "COR-1",
                    payload: new { }));
        }

        private sealed class KoreIdEnvelope
        {
            public string? KoreId { get; set; }
            public string? Body { get; set; }
        }

        private sealed class RecordingMessageBus : IMessageBus
        {
            public List<string> PublishedTopics { get; } = new();
            public List<(string VaultId, string Operation)> VaultOperations { get; } = new();
            public List<string> SecurityEventTypes { get; } = new();
            public Task PublishAsync<T>(string topic, T message) { PublishedTopics.Add(topic); return Task.CompletedTask; }
            public Task<T?> RequestAsync<T>(string topic, object request) where T : class => Task.FromResult<T?>(null);
            public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => Task.CompletedTask;
            public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) => Task.CompletedTask;
            public Task PublishVaultOperationAsync(string vaultId, string operation, object data)
            {
                VaultOperations.Add((vaultId, operation));
                return Task.CompletedTask;
            }
            public Task PublishSecurityEventAsync(string eventType, object data)
            {
                SecurityEventTypes.Add(eventType);
                return Task.CompletedTask;
            }
        }
    }
}
