using System.Collections.Generic;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// Configuration for the KoreNet Event Hubs canonical fan-out sink.
    /// Bound from <c>KoreNet:EventHub</c> section, supports environment variable
    /// override via <c>KORENET_EVENTHUB_CONNECTION_STRING</c>.
    /// </summary>
    public sealed class KoreEventHubOptions
    {
        public const string SectionName = "KoreNet:EventHub";

        /// <summary>
        /// Master feature flag. Off by default — when false, <see cref="NoopKoreEventHubPublisher"/>
        /// is registered and the decorator short-circuits so there is zero runtime
        /// cost on the mint / burn / settle / escalate paths.
        /// </summary>
        public bool Enabled { get; set; }

        /// <summary>
        /// Azure Event Hubs namespace connection string. Either provide this directly
        /// or set <see cref="FullyQualifiedNamespace"/> + use managed identity.
        /// </summary>
        public string? ConnectionString { get; set; }

        /// <summary>
        /// Fully-qualified Event Hubs namespace (e.g. <c>korenet-eventhub-ns.servicebus.windows.net</c>).
        /// Used with Azure.Identity / workload identity when <see cref="ConnectionString"/>
        /// is not set.
        /// </summary>
        public string? FullyQualifiedNamespace { get; set; }

        /// <summary>
        /// Azure Key Vault secret name holding the connection string (when configuring via KV).
        /// </summary>
        public string? ConnectionStringSecretName { get; set; } = "EVENTHUB-CONNECTION-STRING";

        /// <summary>
        /// Map of <see cref="IMessageBus"/> topic name → Event Hub name. Defaults to
        /// identity mapping (topic name used directly as Event Hub name).
        /// </summary>
        public Dictionary<string, string> TopicToEventHub { get; set; } = new();

        /// <summary>
        /// Fail-open semantics for the Event Hub mirror sink. When true (default),
        /// an Event Hub publish failure is logged + audited but never rethrown into
        /// the caller — the authoritative Service Bus publish has already completed,
        /// so the caller's business outcome is preserved and only the secondary
        /// stream-analytics mirror is lost. This matches the existing offline-mode
        /// tolerance of <see cref="MessageBus"/>.
        ///
        /// Set to <c>false</c> only in tests that want to assert failure paths; in
        /// production this would cause Event Hub outages to bubble up and affect
        /// the mint / burn / settle / escalate hot paths, which violates the
        /// fail-open contract the decorator is designed around.
        /// </summary>
        public bool SwallowPublishFailures { get; set; } = true;
    }
}
