using System;
using System.Collections.Concurrent;
using System.Reflection;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// Decorator around an inner <see cref="IMessageBus"/> that mirrors every
    /// <see cref="IMessageBus.PublishAsync{T}(string, T)"/> call to the canonical
    /// Event Hubs fan-out sink in addition to the authoritative Service Bus publish.
    /// </summary>
    /// <remarks>
    /// Wires Event Hub distribution to *every* IMessageBus-consuming service in the
    /// control plane (GBCC, Sentinel, Watchdog, KORS, API, Ops, payment mirror,
    /// correspondent, cards, workflow, blockchain, notification, settlement, vaults,
    /// stripe, wise, teams — 100+ orchestrators) without modifying any of them:
    /// the decorator sits in front of the single DI registration.
    ///
    /// The inner publish is awaited first so that a Service Bus failure surfaces
    /// exactly as it does today; the Event Hub mirror is fire-and-forget-safe with
    /// fail-open semantics enforced inside <see cref="KoreEventHubPublisher"/>.
    /// </remarks>
    public sealed class EventHubMirroringMessageBus : IMessageBus
    {
        private readonly IMessageBus _inner;
        private readonly IKoreEventHubPublisher _eventHub;
        private readonly ILogger<EventHubMirroringMessageBus> _logger;

        public EventHubMirroringMessageBus(
            IMessageBus inner,
            IKoreEventHubPublisher eventHub,
            ILogger<EventHubMirroringMessageBus> logger)
        {
            _inner = inner ?? throw new ArgumentNullException(nameof(inner));
            _eventHub = eventHub ?? throw new ArgumentNullException(nameof(eventHub));
            _logger = logger;
        }

        public async Task PublishAsync<T>(string topic, T message)
        {
            // Canonical sink first — Service Bus remains authoritative. If this
            // throws or logs a warning, existing behaviour is unchanged.
            await _inner.PublishAsync(topic, message).ConfigureAwait(false);

            if (!_eventHub.IsEnabled)
            {
                return;
            }

            try
            {
                var payload = JsonSerializer.Serialize(message);
                var partitionKey = ExtractPartitionKey(message) ?? topic;
                await _eventHub.SendAsync(topic, partitionKey, payload).ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                // Defence-in-depth: even though KoreEventHubPublisher already
                // fail-opens, catch here too so nothing on the control-plane mint /
                // burn / settle / escalate path is ever broken by a stream-sink
                // error.
                _logger.LogWarning(ex,
                    "EventHubMirroringMessageBus: mirror to '{Topic}' failed; canonical Service Bus publish remains authoritative.",
                    topic);
            }
        }

        public Task<T?> RequestAsync<T>(string topic, object request) where T : class
            => _inner.RequestAsync<T>(topic, request);

        public Task SubscribeAsync<T>(string topic, Func<T, Task> handler)
            => _inner.SubscribeAsync<T>(topic, handler);

        public async Task PublishVaultOperationAsync(string vaultId, string operation, object data)
        {
            await _inner.PublishVaultOperationAsync(vaultId, operation, data).ConfigureAwait(false);
            if (!_eventHub.IsEnabled) return;

            try
            {
                var payload = JsonSerializer.Serialize(new { vaultId, operation, data });
                await _eventHub.SendAsync("vault-operations", vaultId ?? "unknown", payload)
                    .ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "EventHubMirroringMessageBus: vault-operations mirror failed for vault '{VaultId}'.",
                    vaultId);
            }
        }

        public async Task PublishSecurityEventAsync(string eventType, object data)
        {
            await _inner.PublishSecurityEventAsync(eventType, data).ConfigureAwait(false);
            if (!_eventHub.IsEnabled) return;

            try
            {
                var payload = JsonSerializer.Serialize(new { eventType, data });
                await _eventHub.SendAsync("security-events", eventType ?? "unknown", payload)
                    .ConfigureAwait(false);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "EventHubMirroringMessageBus: security-events mirror failed for '{EventType}'.",
                    eventType);
            }
        }

        /// <summary>
        /// Canonical KoreNet envelope fields, in priority order, that identify a
        /// single partitionable stream (Uetr / transaction hash / tranche / KoreId / agent).
        /// </summary>
        private static readonly string[] _partitionKeyCandidates =
        {
            "Uetr", "UETR", "UniqueTransactionIdentifier", "TransactionHash",
            "TrancheId", "CustomerKoreId", "KoreId", "AgentId",
        };

        /// <summary>
        /// Per-type cache of the first matching partition-key <see cref="PropertyInfo"/>
        /// so the reflection lookup happens exactly once per <typeparamref name="T"/> the
        /// process ever publishes (settlement / mint / burn hot paths run millions of
        /// times with the same handful of envelope types).
        /// </summary>
        private static readonly ConcurrentDictionary<Type, PropertyInfo?> _partitionKeyPropertyCache = new();

        /// <summary>
        /// Attempts to extract a partition key from a message. Recognises the
        /// common KoreNet envelope fields (<see cref="_partitionKeyCandidates"/>).
        /// Falls back to null → caller uses the topic name (gives all same-topic
        /// events the same partition, preserving per-topic ordering).
        /// </summary>
        private static string? ExtractPartitionKey<T>(T message)
        {
            if (message is null) return null;

            var type = message.GetType();
            var prop = _partitionKeyPropertyCache.GetOrAdd(type, ResolvePartitionKeyProperty);
            if (prop is null) return null;

            var val = prop.GetValue(message)?.ToString();
            return string.IsNullOrWhiteSpace(val) ? null : val;
        }

        private static PropertyInfo? ResolvePartitionKeyProperty(Type type)
        {
            foreach (var propName in _partitionKeyCandidates)
            {
                var prop = type.GetProperty(propName);
                if (prop is not null) return prop;
            }
            return null;
        }
    }
}
