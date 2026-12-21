using System;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services.Fleet
{
    /// <summary>
    /// Configuration for <see cref="FleetHeartbeatBusConsumerService"/>.
    /// Bound from the <c>Fleet:HeartbeatConsumer</c> configuration section,
    /// with environment-variable fallbacks for the Service Bus connection
    /// metadata so secrets can be sourced from Workload Identity / Key Vault
    /// without polluting <c>appsettings.json</c>.
    /// </summary>
    public sealed class FleetHeartbeatBusConsumerOptions
    {
        public const string ConfigurationSection = "Fleet:HeartbeatConsumer";

        /// <summary>
        /// When false, the consumer service exits immediately on startup
        /// without subscribing.  Defaults to true.
        /// </summary>
        public bool Enabled { get; set; } = true;

        /// <summary>
        /// Service Bus namespace fully-qualified domain name (e.g.
        /// <c>korenet.servicebus.windows.net</c>).  Preferred over the
        /// connection-string form so the consumer can authenticate via
        /// Workload Identity (<see cref="Azure.Identity.DefaultAzureCredential"/>).
        /// </summary>
        public string? ServiceBusNamespaceFqdn { get; set; }

        /// <summary>
        /// Service Bus connection string.  Used only when
        /// <see cref="ServiceBusNamespaceFqdn"/> is not configured.
        /// </summary>
        public string? ServiceBusConnectionString { get; set; }

        /// <summary>
        /// Topic the heartbeat producer publishes to.  Defaults to
        /// <c>sentinel-events</c> — the canonical sentinel-domain topic.
        /// </summary>
        public string HeartbeatTopic { get; set; } = "sentinel-events";

        /// <summary>
        /// Subscription this consumer reads from.  Defaults to
        /// <c>korenet-fleet-heartbeat-consumer</c>.  Topology must provision
        /// this subscription with a SqlFilter matching
        /// <c>sys.label = 'agent.heartbeat'</c> (or no filter, in which case
        /// non-heartbeat messages are completed without action).
        /// </summary>
        public string SubscriptionName { get; set; } = "korenet-fleet-heartbeat-consumer";

        /// <summary>
        /// Maximum concurrent message handler invocations.  Default 1 — heartbeat
        /// volume is low and serial processing avoids race conditions in the
        /// in-memory store.
        /// </summary>
        public int MaxConcurrentCalls { get; set; } = 1;

        /// <summary>
        /// Drops heartbeats whose <c>ReportedAt</c> is older than this many
        /// seconds.  Old heartbeats are dead-lettered with reason
        /// <c>heartbeat-too-old</c>.  Default 1800s (30m).  Set 0 to disable.
        /// </summary>
        public int MaxHeartbeatAgeSeconds { get; set; } = 1800;

        public static FleetHeartbeatBusConsumerOptions FromConfiguration(IConfiguration configuration)
        {
            ArgumentNullException.ThrowIfNull(configuration);

            var section = configuration.GetSection(ConfigurationSection);
            var options = new FleetHeartbeatBusConsumerOptions();
            section.Bind(options);

            if (string.IsNullOrWhiteSpace(options.ServiceBusNamespaceFqdn))
            {
                options.ServiceBusNamespaceFqdn =
                    Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN")
                    ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_FQDN");
            }

            if (string.IsNullOrWhiteSpace(options.ServiceBusConnectionString))
            {
                options.ServiceBusConnectionString =
                    Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");
            }

            return options;
        }
    }
}
