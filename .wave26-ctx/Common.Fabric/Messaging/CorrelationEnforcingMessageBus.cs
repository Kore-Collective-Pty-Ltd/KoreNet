using System;
using System.Collections.Concurrent;
using System.Reflection;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// How a <see cref="CorrelationEnforcingMessageBus"/> reacts to a published
    /// envelope that carries no <c>correlationId</c>.
    /// </summary>
    public enum CorrelationEnforcementMode
    {
        /// <summary>No checking (pure pass-through). Cost-free.</summary>
        Off = 0,

        /// <summary>
        /// Log a structured warning and publish anyway. Non-breaking; the safe
        /// default for a staged rollout while correlation-coverage is measured.
        /// </summary>
        Warn = 1,

        /// <summary>
        /// Fail-closed: refuse to publish an uncorrelated envelope (throws before
        /// the inner publish). Enable once dashboards confirm 100% coverage.
        /// </summary>
        Enforce = 2,
    }

    /// <summary>
    /// Decorator around an inner <see cref="IMessageBus"/> that enforces the
    /// KoreNet doctrine "all operations include correlationId" at the single
    /// messaging seam, instead of relying on every one of the 100+ publishing
    /// call-sites to remember to set it.
    /// </summary>
    /// <remarks>
    /// Intentionally NOT wired into the default <c>AddCommonFabric</c> chain: it is
    /// an opt-in decorator (see <c>AddCorrelationEnforcement</c>) so activation is a
    /// staged, reversible rollout (Warn → Enforce) and never silently changes the
    /// live publish behaviour that 100+ orchestrators depend on. Only
    /// <see cref="PublishAsync{T}(string, T)"/> is guarded — it is the generic envelope path;
    /// vault/security publishes carry their own identifiers and pass straight
    /// through. correlationId is read via a per-type cached reflection probe, so
    /// the hot path is a short property read after the first message of each type.
    /// </remarks>
    public sealed class CorrelationEnforcingMessageBus : IMessageBus
    {
        private readonly IMessageBus _inner;
        private readonly ILogger<CorrelationEnforcingMessageBus> _logger;
        private readonly CorrelationEnforcementMode _mode;

        /// <summary>Envelope field names that carry the correlation id.</summary>
        private static readonly string[] _correlationCandidates =
        {
            "CorrelationId", "correlationId",
        };

        private static readonly ConcurrentDictionary<Type, PropertyInfo[]> _cache = new();
        private static readonly PropertyInfo[] _empty = Array.Empty<PropertyInfo>();

        public CorrelationEnforcingMessageBus(
            IMessageBus inner,
            ILogger<CorrelationEnforcingMessageBus> logger,
            CorrelationEnforcementMode mode = CorrelationEnforcementMode.Warn)
        {
            _inner = inner ?? throw new ArgumentNullException(nameof(inner));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
            _mode = mode;
        }

        public Task PublishAsync<T>(string topic, T message) => PublishCoreAsync(topic, message, null);

        public Task PublishAsync<T>(string topic, T message, string messageId) => PublishCoreAsync(topic, message, messageId);

        public Task<bool> TryPublishAsync<T>(string topic, T message, string? messageId = null) =>
            PublishCoreAsync(topic, message, messageId);

        private Task<bool> PublishCoreAsync<T>(string topic, T message, string? messageId)
        {
            if (_mode != CorrelationEnforcementMode.Off && !HasCorrelationId(message))
            {
                if (_mode == CorrelationEnforcementMode.Enforce)
                {
                    // Fail-closed: never publish an uncorrelated envelope.
                    throw new InvalidOperationException(
                        $"CorrelationEnforcingMessageBus: refusing to publish to '{topic}' — " +
                        $"message of type '{typeof(T).Name}' carries no correlationId (fail-closed).");
                }

                // Warn: structured, non-silent, but non-breaking.
                _logger.LogWarning(
                    "CorrelationEnforcingMessageBus: publish to '{Topic}' of type '{MessageType}' has no correlationId; " +
                    "publishing anyway (mode=Warn). This will be refused once enforcement is enabled.",
                    topic, typeof(T).Name);
            }

            // Forward through TryPublishAsync so a skipped delivery (e.g. missing-topic
            // tolerance) is not misreported to the caller as broker acceptance.
            return _inner.TryPublishAsync(topic, message, messageId);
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

        private static bool HasCorrelationId<T>(T message)
        {
            if (message is null) return false;
            var props = _cache.GetOrAdd(message.GetType(), Resolve);
            for (var i = 0; i < props.Length; i++)
            {
                var val = props[i].GetValue(message)?.ToString();
                if (!string.IsNullOrWhiteSpace(val)) return true;
            }
            return false;
        }

        private static PropertyInfo[] Resolve(Type type)
        {
            System.Collections.Generic.List<PropertyInfo>? found = null;
            foreach (var name in _correlationCandidates)
            {
                var prop = type.GetProperty(name);
                if (prop is null) continue;
                found ??= new System.Collections.Generic.List<PropertyInfo>(_correlationCandidates.Length);
                found.Add(prop);
            }
            return found is null ? _empty : found.ToArray();
        }
    }
}
