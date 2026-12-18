using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Common.Fabric.Tests.Messaging
{
    public class EventHubMirroringMessageBusTests
    {
        [Fact]
        public async Task PublishAsync_WhenEventHubDisabled_StillCallsInnerOnce()
        {
            var inner = new RecordingMessageBus();
            var sut = new EventHubMirroringMessageBus(
                inner,
                new NoopKoreEventHubPublisher(),
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishAsync("settlement-events", new { Uetr = "UETR-1", Amount = 100 });

            Assert.Single(inner.PublishedTopics);
            Assert.Equal("settlement-events", inner.PublishedTopics[0]);
        }

        [Fact]
        public async Task PublishAsync_WhenEventHubEnabled_MirrorsToEventHubWithPartitionKey()
        {
            var inner = new RecordingMessageBus();
            var eventHub = new RecordingEventHub(enabled: true);
            var sut = new EventHubMirroringMessageBus(
                inner,
                eventHub,
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishAsync("gbcc-events", new TestEnvelope { Uetr = "UETR-42", Body = "escalate" });

            Assert.Single(inner.PublishedTopics);
            Assert.Equal("gbcc-events", inner.PublishedTopics[0]);

            Assert.Single(eventHub.Sends);
            Assert.Equal("gbcc-events", eventHub.Sends[0].EventHubName);
            Assert.Equal("UETR-42", eventHub.Sends[0].PartitionKey);
            Assert.Contains("UETR-42", eventHub.Sends[0].Payload);
        }

        [Fact]
        public async Task PublishAsync_WhenEventHubThrows_DoesNotBreakInnerPublish()
        {
            var inner = new RecordingMessageBus();
            var eventHub = new ThrowingEventHub();
            var sut = new EventHubMirroringMessageBus(
                inner,
                eventHub,
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishAsync("sentinel-events", new TestEnvelope { Uetr = "UETR-boom" });

            Assert.Single(inner.PublishedTopics);
            Assert.Equal("sentinel-events", inner.PublishedTopics[0]);
        }

        [Fact]
        public async Task PublishAsync_FallsBackToTopicPartitionKey_WhenNoExtractableField()
        {
            var inner = new RecordingMessageBus();
            var eventHub = new RecordingEventHub(enabled: true);
            var sut = new EventHubMirroringMessageBus(
                inner,
                eventHub,
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishAsync("ops-events", new { Payload = "no-partition-fields-here" });

            Assert.Single(eventHub.Sends);
            Assert.Equal("ops-events", eventHub.Sends[0].PartitionKey);
        }

        [Fact]
        public async Task PublishSecurityEventAsync_MirrorsToSecurityEventsHub()
        {
            var inner = new RecordingMessageBus();
            var eventHub = new RecordingEventHub(enabled: true);
            var sut = new EventHubMirroringMessageBus(
                inner,
                eventHub,
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishSecurityEventAsync("TAMPER_DETECTED", new { severity = "HIGH" });

            // Inner Service Bus publish is authoritative — must be called even when
            // the EventHub mirror is active so compliance envelopes continue to land
            // on the canonical 'security.events' Service Bus topic.
            Assert.Single(inner.SecurityEventTypes);
            Assert.Equal("TAMPER_DETECTED", inner.SecurityEventTypes[0]);

            Assert.Single(eventHub.Sends);
            Assert.Equal("security-events", eventHub.Sends[0].EventHubName);
            Assert.Equal("TAMPER_DETECTED", eventHub.Sends[0].PartitionKey);
        }

        [Fact]
        public async Task PublishVaultOperationAsync_MirrorsToVaultOperationsHub()
        {
            var inner = new RecordingMessageBus();
            var eventHub = new RecordingEventHub(enabled: true);
            var sut = new EventHubMirroringMessageBus(
                inner,
                eventHub,
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishVaultOperationAsync("vault-abc", "unlock", new { who = "ops" });

            // Inner Service Bus publish is authoritative — must be called even when
            // the EventHub mirror is active so regulatory-compliance envelopes
            // continue to land on the canonical 'vault.operations' Service Bus topic.
            Assert.Single(inner.VaultOperations);
            Assert.Equal("vault-abc", inner.VaultOperations[0].VaultId);
            Assert.Equal("unlock", inner.VaultOperations[0].Operation);

            Assert.Single(eventHub.Sends);
            Assert.Equal("vault-operations", eventHub.Sends[0].EventHubName);
            Assert.Equal("vault-abc", eventHub.Sends[0].PartitionKey);
        }

        [Fact]
        public async Task PublishAsync_PerMessageProbe_FallsBackToTrancheIdWhenUetrIsNull()
        {
            // Regression for the "all-or-nothing" partitioning cliff. Multi-candidate
            // envelope: Uetr is the highest-priority partition field on the CLR type,
            // but when Uetr is null on an instance the publisher must still use the
            // next populated candidate (TrancheId) rather than collapsing onto a
            // topic-name hash.
            var inner = new RecordingMessageBus();
            var eventHub = new RecordingEventHub(enabled: true);
            var sut = new EventHubMirroringMessageBus(
                inner,
                eventHub,
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishAsync("settlement-events", new MultiCandidateEnvelope
            {
                Uetr = null,
                TrancheId = "TRANCHE-7",
                Body = "settle"
            });

            Assert.Single(eventHub.Sends);
            Assert.Equal("TRANCHE-7", eventHub.Sends[0].PartitionKey);
        }

        [Fact]
        public async Task PublishAsync_PerMessageProbe_PrefersHighestPriorityWhenAllPopulated()
        {
            // Happy path for multi-candidate envelopes: when Uetr is populated the
            // publisher must ignore the lower-priority candidates even though they
            // exist on the type and are also populated.
            var inner = new RecordingMessageBus();
            var eventHub = new RecordingEventHub(enabled: true);
            var sut = new EventHubMirroringMessageBus(
                inner,
                eventHub,
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishAsync("settlement-events", new MultiCandidateEnvelope
            {
                Uetr = "UETR-top",
                TrancheId = "TRANCHE-lower",
                Body = "settle"
            });

            Assert.Single(eventHub.Sends);
            Assert.Equal("UETR-top", eventHub.Sends[0].PartitionKey);
        }

        [Fact]
        public async Task PublishAsync_PerMessageProbe_FallsBackToTopicWhenAllCandidatesEmpty()
        {
            // Null / whitespace across every populated-on-type candidate must fall
            // back to the topic name (safe default). Regression guard: the publisher
            // must not throw and must not emit an empty-string partition key.
            var inner = new RecordingMessageBus();
            var eventHub = new RecordingEventHub(enabled: true);
            var sut = new EventHubMirroringMessageBus(
                inner,
                eventHub,
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishAsync("settlement-events", new MultiCandidateEnvelope
            {
                Uetr = null,
                TrancheId = "   ",
                Body = "settle"
            });

            Assert.Single(eventHub.Sends);
            Assert.Equal("settlement-events", eventHub.Sends[0].PartitionKey);
        }

        [Fact]
        public async Task PublishAsync_PerMessageProbe_ReusesCacheAcrossRepeatedPublishes()
        {
            // The reflection scan is per-type, cached for the process lifetime.
            // This test publishes three messages of the same envelope type with
            // different partition-key values and asserts the publisher picks the
            // correct candidate each time — i.e. the cache does not lock in one
            // value for the whole type.
            var inner = new RecordingMessageBus();
            var eventHub = new RecordingEventHub(enabled: true);
            var sut = new EventHubMirroringMessageBus(
                inner,
                eventHub,
                NullLogger<EventHubMirroringMessageBus>.Instance);

            await sut.PublishAsync("settlement-events", new MultiCandidateEnvelope
            {
                Uetr = "UETR-A",
                TrancheId = "TRANCHE-A",
            });
            await sut.PublishAsync("settlement-events", new MultiCandidateEnvelope
            {
                Uetr = null,
                TrancheId = "TRANCHE-B",
            });
            await sut.PublishAsync("settlement-events", new MultiCandidateEnvelope
            {
                Uetr = "UETR-C",
                TrancheId = null,
            });

            Assert.Equal(3, eventHub.Sends.Count);
            Assert.Equal("UETR-A", eventHub.Sends[0].PartitionKey);
            Assert.Equal("TRANCHE-B", eventHub.Sends[1].PartitionKey);
            Assert.Equal("UETR-C", eventHub.Sends[2].PartitionKey);
        }

        private sealed class TestEnvelope
        {
            public string Uetr { get; set; } = string.Empty;
            public string Body { get; set; } = string.Empty;
        }

        /// <summary>
        /// Regression envelope that carries multiple partition-key candidates
        /// (<c>Uetr</c> + <c>TrancheId</c>) so the per-message probe behaviour
        /// can be asserted across populated / null / whitespace combinations.
        /// </summary>
        private sealed class MultiCandidateEnvelope
        {
            public string? Uetr { get; set; }
            public string? TrancheId { get; set; }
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

        private sealed class RecordingEventHub : IKoreEventHubPublisher
        {
            public List<(string EventHubName, string PartitionKey, string Payload)> Sends { get; } = new();
            public RecordingEventHub(bool enabled) { IsEnabled = enabled; }
            public bool IsEnabled { get; }
            public Task SendAsync(string eventHubName, string partitionKey, string payload, CancellationToken ct = default)
            {
                Sends.Add((eventHubName, partitionKey, payload));
                return Task.CompletedTask;
            }
        }

        private sealed class ThrowingEventHub : IKoreEventHubPublisher
        {
            public bool IsEnabled => true;
            public Task SendAsync(string eventHubName, string partitionKey, string payload, CancellationToken ct = default)
                => throw new InvalidOperationException("event hub outage");
        }
    }
}
