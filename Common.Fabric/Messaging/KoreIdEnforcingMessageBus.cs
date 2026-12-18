using System;
using System.Collections.Concurrent;
using System.Reflection;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// How a <see cref="KoreIdEnforcingMessageBus"/> reacts to a published
    /// envelope that carries no <c>koreId</c>.
    /// </summary>
    public enum KoreIdEnforcementMode
    {
        /// <summary>No checking (pure pass-through). Cost-free.</summary>
        Off = 0,

        /// <summary>
        /// Log a structured warning and publish anyway. Non-breaking; the safe
        /// default for a staged rollout while koreId-coverage is measured.
        /// </summary>
        Warn = 1,

        /// <summary>
        /// Fail-closed: refuse to publish a KoreID-less envelope (throws before
        /// the inner publish). Enable once dashboards confirm 100% coverage.
        /// </summary>
        Enforce = 2,
    }

    /// <summary>
    /// Decorator around an inner <see cref="IMessageBus"/> that enforces the
    /// KoreNet doctrine "every event bus message carries a KoreID" at the single
    /// messaging seam, instead of relying on every one of the 100+ publishing
    /// call-sites to remember to set it.
    /// </summary>
    /// <remarks>
    /// Mirrors <see cref="CorrelationEnforcingMessageBus"/> exactly. Intentionally
    /// NOT wired into the default <c>AddCommonFabric</c> chain: it is an opt-in
    /// decorator (see <c>AddKoreIdEnforcement</c>) so activation is a staged,
    /// reversible rollout (Warn → Enforce) and never silently changes the live
    /// publish behaviour that 100+ orchestrators depend on. Only
    /// <see cref="PublishAsync{T}(string, T)"/> is guarded — it is the generic envelope path;
    /// vault/security publishes carry their own identifiers and pass straight
    /// through. koreId is read via a per-type cached reflection probe, so the hot
    /// path is a short property read after the first message of each type. It
    /// composes cleanly with the correlation decorator: wrap the inner bus with
    /// both and each publish is checked for correlationId AND koreId.
    /// </remarks>
    public sealed class KoreIdEnforcingMessageBus : IMessageBus
    {
        private readonly IMessageBus _inner;
        private readonly ILogger<KoreIdEnforcingMessageBus> _logger;
        private readonly KoreIdEnforcementMode _mode;
        private readonly bool _requirePredecessor;

        /// <summary>Envelope field names that carry the message's own KoreID.</summary>
        private static readonly string[] _koreIdCandidates =
        {
            "KoreId", "koreId", "KoreID", "koreID", "Kore_Id", "kore_id",
        };

        /// <summary>
        /// Envelope field names that carry the sender/predecessor KoreID — the
        /// KoreID of the module/component/actor that published the message, which
        /// is the predecessor of the message's own KoreID in the lineage graph.
        /// </summary>
        private static readonly string[] _predecessorCandidates =
        {
            "SenderKoreId", "senderKoreId", "SenderKoreID", "senderKoreID",
            "PredecessorKoreId", "predecessorKoreId", "PredecessorKoreID",
            "sender_kore_id", "predecessor_kore_id",
        };

        private static readonly ConcurrentDictionary<Type, PropertyInfo[]> _cache = new();
        private static readonly ConcurrentDictionary<Type, PropertyInfo[]> _predecessorCache = new();
        private static readonly PropertyInfo[] _empty = Array.Empty<PropertyInfo>();

        /// <param name="requirePredecessor">
        /// When true, the message must ALSO carry a sender/predecessor KoreID so
        /// the KoreID lineage chain is never broken. Off by default so activation
        /// is a separate, staged step from message-KoreID enforcement.
        /// </param>
        public KoreIdEnforcingMessageBus(
            IMessageBus inner,
            ILogger<KoreIdEnforcingMessageBus> logger,
            KoreIdEnforcementMode mode = KoreIdEnforcementMode.Warn,
            bool requirePredecessor = false)
        {
            _inner = inner ?? throw new ArgumentNullException(nameof(inner));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
            _mode = mode;
            _requirePredecessor = requirePredecessor;
        }

        public Task PublishAsync<T>(string topic, T message) => PublishCoreAsync(topic, message, null);

        public Task PublishAsync<T>(string topic, T message, string messageId) => PublishCoreAsync(topic, message, messageId);

        public Task<bool> TryPublishAsync<T>(string topic, T message, string? messageId = null) =>
            PublishCoreAsync(topic, message, messageId);

        private Task<bool> PublishCoreAsync<T>(string topic, T message, string? messageId)
        {
            if (_mode != KoreIdEnforcementMode.Off)
            {
                if (!HasKoreId(message))
                    ReportMissing(topic, typeof(T).Name, "koreId");

                if (_requirePredecessor && !HasPredecessorKoreId(message))
                    ReportMissing(topic, typeof(T).Name, "senderKoreId (predecessor)");
            }

            // Forward through TryPublishAsync so a skipped delivery (e.g. missing-topic
            // tolerance) is not misreported to the caller as broker acceptance.
            return _inner.TryPublishAsync(topic, message, messageId);
        }

        private void ReportMissing(string topic, string messageType, string field)
        {
            if (_mode == KoreIdEnforcementMode.Enforce)
            {
                // Fail-closed: never publish an envelope missing a required KoreID field.
                throw new InvalidOperationException(
                    $"KoreIdEnforcingMessageBus: refusing to publish to '{topic}' — " +
                    $"message of type '{messageType}' carries no {field} (fail-closed).");
            }

            // Warn: structured, non-silent, but non-breaking.
            _logger.LogWarning(
                "KoreIdEnforcingMessageBus: publish to '{Topic}' of type '{MessageType}' has no {Field}; " +
                "publishing anyway (mode=Warn). This will be refused once enforcement is enabled.",
                topic, messageType, field);
        }

        public Task<T?> RequestAsync<T>(string topic, object request) where T : class
            => _inner.RequestAsync<T>(topic, request);

        public Task SubscribeAsync<T>(string topic, Func<T, Task> handler)
            => _inner.SubscribeAsync<T>(topic, handler);

        public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler)
            => _inner.SubscribeToTopicAsync<T>(topic, subscription, handler);

        public Task PublishVaultOperationAsync(string vaultId, string operation, object data)
            => _inner.PublishVaultOperationAsync(vaultId, operation, data);

        public Task PublishSecurityEventAsync(string eventType, object data)
            => _inner.PublishSecurityEventAsync(eventType, data);

        private static bool HasKoreId<T>(T message)
        {
            if (message is null) return false;
            var props = _cache.GetOrAdd(message.GetType(), t => Resolve(t, _koreIdCandidates));
            for (var i = 0; i < props.Length; i++)
            {
                var val = props[i].GetValue(message)?.ToString();
                if (!string.IsNullOrWhiteSpace(val)) return true;
            }
            return false;
        }

        private static bool HasPredecessorKoreId<T>(T message)
        {
            if (message is null) return false;
            var props = _predecessorCache.GetOrAdd(message.GetType(), t => Resolve(t, _predecessorCandidates));
            for (var i = 0; i < props.Length; i++)
            {
                var val = props[i].GetValue(message)?.ToString();
                if (!string.IsNullOrWhiteSpace(val)) return true;
            }
            return false;
        }

        private static PropertyInfo[] Resolve(Type type, string[] candidates)
        {
            System.Collections.Generic.List<PropertyInfo>? found = null;
            foreach (var name in candidates)
            {
                var prop = type.GetProperty(name);
                if (prop is null) continue;
                found ??= new System.Collections.Generic.List<PropertyInfo>(candidates.Length);
                found.Add(prop);
            }
            return found is null ? _empty : found.ToArray();
        }
    }
}
