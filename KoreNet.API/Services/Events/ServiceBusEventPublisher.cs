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
        /// Real Service Bus topic names that resolve to themselves rather than the
        /// default queue. Without this list a publish to e.g. "rail-events" (the
        /// Universal Settlement delivery topic consumed by every bank agent) was
        /// silently normalized onto "korenet.events", so bank-facing instructions
        /// could never reach the bank-agent subscriptions.
        /// </summary>
        private static readonly HashSet<string> DirectTopicNames = new(StringComparer.OrdinalIgnoreCase)
        {
            "rail-events", "settlement-events", "payment-finality", "pasa-events",
            "uetr-events", "vault-events", "nostro-events", "ledger-events",
            "ull-events", "toggle-events", "corridor-events", "connector-events",
            "agent-fleet-events", "operations-events", "global-mesh-events",
            "quantum-satellite-mesh-events", "omega777-mesh-events",
            "infinity-vortex-events", "global-infinity-mesh-events",
            "grpc-events", "sentinel-events", "control-plane-events",
            "korenet-registry-events", "korenet-graph-events",
            "korenet-github-events", "institution-bpm-events",
            "bank-escalation-events", "quest-decision-log",
            "quest-campaign-events", "royal-vault-events",
            "corporate-vault-events", "sovereign-vault-events"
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

        public async Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            var client = ResolveClient(topic);
            if (!_isConnected || client == null)
            {
                _logger.LogWarning("ServiceBusEventPublisher: Not connected, skipping publish for topic: {Topic}", topic);
                throw new InvalidOperationException("Service Bus not connected");
            }

            try
            {
                var destination = ResolveDestination(topic);
                var cacheKey = $"{client.FullyQualifiedNamespace}|{destination}";
                var sender = _senders.GetOrAdd(cacheKey, _ => client.CreateSender(destination));

                var body = JsonSerializer.Serialize(payload);
                var message = new ServiceBusMessage(Encoding.UTF8.GetBytes(body))
                {
                    Subject = topic,
                    ContentType = "application/json",
                    MessageId = $"ID-{Guid.NewGuid():N}"
                };

                ApplyEnvelopeProperties(message, payload);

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

        private ServiceBusClient? ResolveClient(string topic)
        {
            if (ServiceBusTopics.Contains(topic))
                return _bondClient ?? _signalClient;

            return _signalClient ?? _bondClient;
        }

        private string ResolveDestination(string topic)
        {
            if (ServiceBusTopics.Contains(topic))
                return topic;

            if (DirectTopicNames.Contains(topic))
                return topic;

            if (topic.StartsWith("korenet-", StringComparison.OrdinalIgnoreCase) ||
                topic.StartsWith("quest-", StringComparison.OrdinalIgnoreCase))
                return topic;

            return NormalizeQueueName(topic);
        }

        private static void ApplyEnvelopeProperties(ServiceBusMessage message, object payload)
        {
            string? correlationId = null;
            string? causationId = null;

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
                }
            }
            catch
            {
                // fail open on envelope parse — still publish with generated correlationId
            }

            correlationId ??= Guid.NewGuid().ToString();
            message.CorrelationId = correlationId;
            message.ApplicationProperties["correlationId"] = correlationId;
            message.ApplicationProperties["schemaVersion"] = "1.0";

            if (!string.IsNullOrEmpty(causationId))
                message.ApplicationProperties["causationId"] = causationId;
        }

        private string NormalizeQueueName(string topic)
        {
            if (topic.StartsWith("vault.", StringComparison.Ordinal)) return "korenet.vault.events";
            if (topic.StartsWith("bank.", StringComparison.Ordinal)) return "korenet.bank.events";
            if (topic.StartsWith("compliance.", StringComparison.Ordinal)) return "korenet.compliance.events";
            if (topic.StartsWith("settlement.", StringComparison.Ordinal)) return "korenet.settlement.events";
            if (topic.StartsWith("gbcc.", StringComparison.Ordinal)) return topic;
            if (topic.StartsWith("treasury.", StringComparison.Ordinal)) return topic;

            return _defaultQueueName;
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
