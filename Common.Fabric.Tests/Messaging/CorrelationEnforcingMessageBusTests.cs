using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Common.Fabric.Tests.Messaging
{
    public class CorrelationEnforcingMessageBusTests
    {
        [Fact]
        public async Task Warn_PublishesEvenWithoutCorrelationId()
        {
            var inner = new RecordingMessageBus();
            var sut = new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance,
                CorrelationEnforcementMode.Warn);

            await sut.PublishAsync("settlement-events", new { Amount = 100 });

            Assert.Single(inner.PublishedTopics); // non-breaking: still published
        }

        [Fact]
        public async Task Enforce_FailsClosedWhenCorrelationIdMissing()
        {
            var inner = new RecordingMessageBus();
            var sut = new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance,
                CorrelationEnforcementMode.Enforce);

            await Assert.ThrowsAsync<InvalidOperationException>(
                () => sut.PublishAsync("settlement-events", new { Amount = 100 }));

            Assert.Empty(inner.PublishedTopics); // never published the uncorrelated envelope
        }

        [Fact]
        public async Task Enforce_PublishesWhenCorrelationIdPresent()
        {
            var inner = new RecordingMessageBus();
            var sut = new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance,
                CorrelationEnforcementMode.Enforce);

            await sut.PublishAsync("settlement-events",
                new CorrelatedEnvelope { CorrelationId = "COR-1", Body = "settle" });

            Assert.Single(inner.PublishedTopics);
            Assert.Equal("settlement-events", inner.PublishedTopics[0]);
        }

        [Fact]
        public async Task Enforce_TreatsWhitespaceCorrelationIdAsMissing()
        {
            var inner = new RecordingMessageBus();
            var sut = new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance,
                CorrelationEnforcementMode.Enforce);

            await Assert.ThrowsAsync<InvalidOperationException>(
                () => sut.PublishAsync("settlement-events",
                    new CorrelatedEnvelope { CorrelationId = "   ", Body = "x" }));

            Assert.Empty(inner.PublishedTopics);
        }

        [Fact]
        public async Task Enforce_AcceptsLowerCaseCorrelationIdField()
        {
            var inner = new RecordingMessageBus();
            var sut = new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance,
                CorrelationEnforcementMode.Enforce);

            await sut.PublishAsync("ops-events", new { correlationId = "COR-lower", body = "x" });

            Assert.Single(inner.PublishedTopics);
        }

        [Fact]
        public async Task Off_NeverChecksAndAlwaysPassesThrough()
        {
            var inner = new RecordingMessageBus();
            var sut = new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance,
                CorrelationEnforcementMode.Off);

            await sut.PublishAsync("settlement-events", new { Amount = 100 });

            Assert.Single(inner.PublishedTopics);
        }

        [Fact]
        public async Task VaultAndSecurityAndRequestPassThrough()
        {
            var inner = new RecordingMessageBus();
            var sut = new CorrelationEnforcingMessageBus(
                inner, NullLogger<CorrelationEnforcingMessageBus>.Instance,
                CorrelationEnforcementMode.Enforce);

            await sut.PublishVaultOperationAsync("vault-1", "unlock", new { who = "ops" });
            await sut.PublishSecurityEventAsync("TAMPER", new { severity = "HIGH" });

            Assert.Single(inner.VaultOperations);
            Assert.Single(inner.SecurityEventTypes);
        }

        private sealed class CorrelatedEnvelope
        {
            public string? CorrelationId { get; set; }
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
