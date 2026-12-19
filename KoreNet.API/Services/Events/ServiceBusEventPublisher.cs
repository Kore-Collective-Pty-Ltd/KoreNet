using System;
using System.Collections.Generic;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Messaging
{
    public class ServiceBusEventPublisher : IEventPublisher, IDisposable
    {
        private static readonly HashSet<string> ServiceBusTopics = new(StringComparer.OrdinalIgnoreCase)
        {
            "quest-decision-log",
            "quest-campaign-events",
            "korenet-payment-errors",
            "korenet-settlement-errors",
            "korenet-compliance-errors",
            "korenet-infrastructure-errors",
            "korenet-vault-errors",
            "sentinel-events"
        };

        /// <summary>
        /// Topics that exist only on the SIGNAL namespace (korenet-servicebus-premium — the client built from
        /// <c>Events:ServiceBus:*</c>) and are published to the topic of the same name with NO bond
        /// fallback. <c>rail-events</c> carries bank-bound instructions to the per-bank
        /// <c>&lt;bank&gt;-ledger-sync</c> subscriptions read by the bank agents.
        /// </summary>
        private static readonly HashSet<string> SignalBusTopics = new(StringComparer.OrdinalIgnoreCase)
        {
            "rail-events"
        };

        private readonly ILogger<ServiceBusEventPublisher> _logger;
        private readonly ServiceBusClient? _signalClient;
        private readonly ServiceBusClient? _bondClient;
        private readonly string _defaultQueueName;
        private readonly bool _isConnected;
        private readonly System.Collections.Concurrent.ConcurrentDictionary<string, ServiceBusSender> _senders = new();

        public ServiceBusEventPublisher(IConfiguration config, ILogger<ServiceBusEventPublisher> logger)
        {
            _logger = logger;
            _defaultQueueName = config["Events:ServiceBus:DefaultQueue"] ?? "korenet.events";

            // (Slice G) Workload-Identity-first construction.
            //
            // Both the signal and bond clients are produced by ServiceBusClientFactory,
            // which prefers FQDN + DefaultAzureCredential over a connection string
            // and rejects connection strings that do not point at a managed Azure
            // Service Bus endpoint (see AzureServiceBusManagedPolicy).
            //
            // Configuration surface, in resolution order:
            //   signal bus:  Events:ServiceBus:NamespaceFqdn       (preferred)
            //                Events:ServiceBus:ConnectionString     (managed conn-string)
            //                env SERVICE_BUS_NAMESPACE_FQDN / AZURE_SERVICEBUS_FQDN
            //                env AZURE_SERVICEBUS_CONNECTION_STRING / SERVICEBUS_CONNECTION_STRING /
            //                    MessageBus__ServiceBusConnectionString
            //                Legacy fallback config keys (preserved from pre-Slice-G):
            //                    ServiceBus:ConnectionString
            //                    MessageBus:ServiceBusConnectionString
            //   bond   bus:  Events:ServiceBus:Bond:NamespaceFqdn   (preferred, nested)
            //                Events:ServiceBus:Bond:ConnectionString
            //                Events:ServiceBus:BondConnectionString (FLAT — what the
            //                    korenet-api Helm chart actually injects via the env
            //                    var Events__ServiceBus__BondConnectionString)
            //                AzureServiceBus:BondConnectionString   (legacy)
            //                env AZURE_SERVICEBUS_BOND_FQDN (scoped) /
            //                    AZURE_SERVICEBUS_BOND_CONNECTION_STRING (scoped)
            //                NEVER falls through to the signal-bus global env vars
            //                (which would silently misroute every control-plane error
            //                topic onto the signal namespace).
            var signalClient = ServiceBusClientFactory.Create(
                config,
                logger,
                new ServiceBusClientFactoryOptions
                {
                    ConfigurationSection = "Events:ServiceBus",
                    ClientLabel = "signal",
                    AdditionalConnectionStringConfigKeys = new[]
                    {
                        "ServiceBus:ConnectionString",
                        "MessageBus:ServiceBusConnectionString",
                    },
                });

            var bondClient = ServiceBusClientFactory.Create(
                config,
                logger,
                new ServiceBusClientFactoryOptions
                {
                    ConfigurationSection = "Events:ServiceBus:Bond",
                    ClientLabel = "bond",
                    AdditionalConnectionStringConfigKeys = new[]
                    {
                        // FLAT key the Helm chart injects (Events__ServiceBus__BondConnectionString).
                        "Events:ServiceBus:BondConnectionString",
                        "AzureServiceBus:BondConnectionString",
                    },
                    // Scoped env vars only — must NOT fall through to the signal-bus
                    // global env vars.
                    FqdnEnvVars = new[] { "AZURE_SERVICEBUS_BOND_FQDN" },
                    ConnectionStringEnvVars = new[] { "AZURE_SERVICEBUS_BOND_CONNECTION_STRING" },
                });

            if (bondClient == null && signalClient != null)
            {
                bondClient = signalClient;
                _logger.LogWarning(
                    "ServiceBusEventPublisher: Bond bus unavailable; control-plane topics will use signal bus (may fail for quest-/korenet-*-errors topics)");
            }

            _signalClient = signalClient;
            _bondClient = bondClient;
            _isConnected = signalClient != null || bondClient != null;
            if (!_isConnected)
                _logger.LogWarning("ServiceBusEventPublisher: No Workload-Identity FQDN and no managed connection string found; publisher disabled (fail-closed)");
        }

        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
            => PublishCoreAsync(topic, payload, applicationProperties: null, ct);

        public Task PublishAsync(
            string topic,
            object payload,
            IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default)
        {
            ArgumentNullException.ThrowIfNull(applicationProperties);
            return PublishCoreAsync(topic, payload, applicationProperties, ct);
        }

        private async Task PublishCoreAsync(
            string topic,
            object payload,
            IReadOnlyDictionary<string, object>? applicationProperties,
            CancellationToken ct)
        {
            var client = ResolveClient(topic);
            if (!_isConnected || client == null)
            {
                _logger.LogWarning("ServiceBusEventPublisher: Not connected, skipping publish for topic: {Topic} (bus={Bus})", topic, ResolveBus(topic));
                throw new InvalidOperationException("Service Bus not connected");
            }

            try
            {
                var destination = ResolveDestination(topic);
                var cacheKey = $"{client.FullyQualifiedNamespace}|{destination}";
                var sender = _senders.GetOrAdd(cacheKey, _ => client.CreateSender(destination));

                var message = BuildMessage(topic, payload, applicationProperties, _logger);

                await sender.SendMessageAsync(message, ct);
                _logger.LogDebug(
                    "ServiceBusEventPublisher: Published to {Destination}, subject={Topic}, correlationId={CorrelationId}",
                    destination, topic, message.CorrelationId);
            }
            catch (ServiceBusException ex) when (ex.Reason == ServiceBusFailureReason.MessagingEntityNotFound)
            {
                _logger.LogWarning("ServiceBusEventPublisher: Destination '{Topic}' not found.", topic);
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "ServiceBusEventPublisher: Failed to publish to topic: {Topic}", topic);
                throw;
            }
        }

        private ServiceBusClient? ResolveClient(string topic) => ResolveBus(topic) switch
        {
            // No bond fallback: the topic only exists on the signal namespace; publishing it on
            // the bond namespace would be a silent misroute. Null => "not connected" (fail-closed).
            BusSelection.SignalOnly => _signalClient,
            BusSelection.BondPreferred => _bondClient ?? _signalClient,
            _ => _signalClient ?? _bondClient,
        };

        private string ResolveDestination(string topic) => ResolveDestination(topic, _defaultQueueName);

        /// <summary>Which Service Bus client a topic is published through.</summary>
        internal enum BusSelection
        {
            /// <summary>Signal client, falling back to bond (legacy default for all other names).</summary>
            SignalPreferred,
            /// <summary>Bond client, falling back to signal (<see cref="ServiceBusTopics"/>).</summary>
            BondPreferred,
            /// <summary>Signal client only, no fallback (<see cref="SignalBusTopics"/>).</summary>
            SignalOnly,
        }

        internal static BusSelection ResolveBus(string topic)
        {
            if (SignalBusTopics.Contains(topic))
                return BusSelection.SignalOnly;

            return ServiceBusTopics.Contains(topic) ? BusSelection.BondPreferred : BusSelection.SignalPreferred;
        }

        internal static string ResolveDestination(string topic, string defaultQueueName)
        {
            if (SignalBusTopics.TryGetValue(topic, out var signalTopic))
                return signalTopic;

            if (ServiceBusTopics.Contains(topic))
                return topic;

            if (topic.StartsWith("korenet-", StringComparison.OrdinalIgnoreCase) ||
                topic.StartsWith("quest-", StringComparison.OrdinalIgnoreCase))
                return topic;

            return NormalizeQueueName(topic, defaultQueueName);
        }

        /// <summary>
        /// Envelope-managed application properties. Caller-supplied properties never override these
        /// (they are derived from the payload so consumers can trust them to match the body).
        /// </summary>
        private static readonly HashSet<string> EnvelopeManagedProperties = new(StringComparer.OrdinalIgnoreCase)
        {
            "correlationId",
            "causationId",
            "schemaVersion",
            "actorId",
            "auditId",
            "receiptId",
        };

        /// <summary>
        /// Builds the outbound message. The body is the plain JSON serialisation of
        /// <paramref name="payload"/> (no encryption in this publisher); caller-supplied
        /// <paramref name="applicationProperties"/> are copied verbatim as broker-visible
        /// properties after the envelope properties, so SQL subscription filters can read them.
        /// </summary>
        internal static ServiceBusMessage BuildMessage(
            string topic,
            object payload,
            IReadOnlyDictionary<string, object>? applicationProperties,
            ILogger? logger = null)
        {
            var body = JsonSerializer.Serialize(payload);
            var message = new ServiceBusMessage(Encoding.UTF8.GetBytes(body))
            {
                Subject = topic,
                ContentType = "application/json",
                MessageId = $"ID-{Guid.NewGuid():N}"
            };

            ApplyEnvelopeProperties(message, payload);

            if (applicationProperties is not null)
            {
                foreach (var (key, value) in applicationProperties)
                {
                    if (string.IsNullOrWhiteSpace(key))
                        throw new ArgumentException("Application property keys must be non-empty.", nameof(applicationProperties));
                    if (value is null)
                        throw new ArgumentException($"Application property '{key}' must not be null.", nameof(applicationProperties));
                    if (EnvelopeManagedProperties.Contains(key))
                    {
                        logger?.LogWarning(
                            "ServiceBusEventPublisher: ignoring caller application property {Property} on topic {Topic}; it is envelope-managed. correlationId={CorrelationId}",
                            key, topic, message.CorrelationId);
                        continue;
                    }

                    message.ApplicationProperties[key] = value;
                }
            }

            return message;
        }

        private static void ApplyEnvelopeProperties(ServiceBusMessage message, object payload)
        {
<<<<<<< origin/main
            string? correlationId = null;
            string? causationId = null;
            string? actorId = null;
            string? auditId = null;
            string? receiptId = null;

            try
            {
                var element = payload is JsonElement je
                    ? je
                    : JsonSerializer.SerializeToElement(payload);

                if (element.ValueKind == JsonValueKind.Object)
                {
                    if (element.TryGetProperty("correlationId", out var c) && c.ValueKind == JsonValueKind.String)
                        correlationId = c.GetString();
                    if (element.TryGetProperty("causationId", out var ca) && ca.ValueKind == JsonValueKind.String)
                        causationId = ca.GetString();
                    if (element.TryGetProperty("actorId", out var a) && a.ValueKind == JsonValueKind.String)
                        actorId = a.GetString();
                    else if (element.TryGetProperty("actor", out var act) && act.ValueKind == JsonValueKind.String)
                        actorId = act.GetString();
                    else if (element.TryGetProperty("source", out var s) && s.ValueKind == JsonValueKind.String)
                        actorId = s.GetString();
                    if (element.TryGetProperty("auditId", out var au) && au.ValueKind == JsonValueKind.String)
                        auditId = au.GetString();
                    if (element.TryGetProperty("receiptId", out var r) && r.ValueKind == JsonValueKind.String)
                        receiptId = r.GetString();
                }
            }
            catch
            {
                // fail open on envelope parse — still publish with generated correlationId
            }

            correlationId ??= Guid.NewGuid().ToString();
            actorId ??= Environment.GetEnvironmentVariable("KORE_ACTOR_ID") ?? "service:korenet-api";
            auditId ??= $"aud-{Guid.NewGuid():N}";
            receiptId ??= $"rcp-{Guid.NewGuid():N}";

            message.CorrelationId = correlationId;
            message.ApplicationProperties["correlationId"] = correlationId;
            message.ApplicationProperties["schemaVersion"] = "1.0";
            message.ApplicationProperties["actorId"] = actorId;
            message.ApplicationProperties["auditId"] = auditId;
            message.ApplicationProperties["receiptId"] = receiptId;

            if (!string.IsNullOrEmpty(causationId))
                message.ApplicationProperties["causationId"] = causationId;
=======
            // Delegated to the shared implementation so every publish path in the fleet
            // stamps the same PUB-05 audit envelope (correlationId/actorId/auditId/receiptId).
            EventEnvelopeStamping.Apply(message, payload, "service:korenet-api");
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        }

        private static string NormalizeQueueName(string topic, string defaultQueueName)
        {
            if (topic.StartsWith("vault.", StringComparison.Ordinal)) return "korenet.vault.events";
            if (topic.StartsWith("bank.", StringComparison.Ordinal)) return "korenet.bank.events";
            if (topic.StartsWith("compliance.", StringComparison.Ordinal)) return "korenet.compliance.events";
            if (topic.StartsWith("settlement.", StringComparison.Ordinal)) return "korenet.settlement.events";
            if (topic.StartsWith("gbcc.", StringComparison.Ordinal)) return topic;
            if (topic.StartsWith("treasury.", StringComparison.Ordinal)) return topic;

            return defaultQueueName;
        }

        public Task<bool> HealthAsync(CancellationToken ct = default)
        {
            return Task.FromResult(_isConnected && (_signalClient != null || _bondClient != null));
        }

        public void Dispose()
        {
            foreach (var sender in _senders.Values)
            {
                try
                {
                    sender.DisposeAsync().AsTask().GetAwaiter().GetResult();
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "ServiceBusEventPublisher: Error disposing sender");
                }
            }
            _senders.Clear();

            try
            {
                if (!ReferenceEquals(_signalClient, _bondClient))
                    _signalClient?.DisposeAsync().AsTask().GetAwaiter().GetResult();
                _bondClient?.DisposeAsync().AsTask().GetAwaiter().GetResult();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "ServiceBusEventPublisher: Error disposing client");
            }
        }
    }
}
