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
        /// Fail-closed semantics for the publisher itself. When true, an Event Hub
        /// publish failure is logged + audited but never rethrown into the caller —
        /// matches the existing <see cref="MessageBus"/> offline-mode behaviour.
        /// Default: true. Only set false in tests to assert failure paths.
        /// </summary>
        public bool SwallowPublishFailures { get; set; } = true;
    }
}
