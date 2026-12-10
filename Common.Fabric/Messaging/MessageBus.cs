using System;
using System.Collections.Concurrent;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;

namespace Common.Fabric.Messaging
{
    public class MessageBus : IMessageBus
    {
        private readonly ServiceBusClient? _serviceBusClient;
        private readonly ConcurrentDictionary<string, ServiceBusSender> _senders = new();
        private readonly ConcurrentDictionary<string, ServiceBusProcessor> _processors = new();
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly IRegulatoryComplianceService _complianceService;
        private readonly string _defaultTopicName;
        private readonly bool _isConnected;
        private readonly bool _continueOnMissingEntity;
        private readonly ILogger<MessageBus> _logger;

        public MessageBus(IConfiguration config, IEncryptionService encryption, IAuditTrail auditTrail, IRegulatoryComplianceService complianceService, ILogger<MessageBus> logger)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
            _complianceService = complianceService;
            _logger = logger;
            _defaultTopicName = config["MessageBus:TopicName"] ?? "korenet-events";
            _continueOnMissingEntity =
                string.Equals(
                    Environment.GetEnvironmentVariable("Messaging__ServiceBus__ContinueOnMissingEntity"),
                    "true",
                    StringComparison.OrdinalIgnoreCase)
                || string.Equals(
                    Environment.GetEnvironmentVariable("MessageBus__ContinueOnMissingEntity"),
                    "true",
                    StringComparison.OrdinalIgnoreCase)
                || config.GetValue("Messaging:ServiceBus:ContinueOnMissingEntity", false)
                || config.GetValue("MessageBus:ContinueOnMissingEntity", false);

            // Workload-Identity-first via Common.Fabric.Messaging.ServiceBusClientFactory.
            //
            // Configuration surface, in resolution order:
            //   FQDN  (preferred):  MessageBus:NamespaceFqdn / ServiceBusNamespaceFqdn / Fqdn
            //                       env SERVICE_BUS_NAMESPACE_FQDN / AZURE_SERVICEBUS_FQDN
            //   Conn  (fallback):   MessageBus:ConnectionString (managed only)
            //                       + all the legacy config keys that pre-Slice-G code
            //                         resolved manually, passed via
            //                         AdditionalConnectionStringConfigKeys so callers
            //                         that still set them keep working
            //                       env AZURE_SERVICEBUS_CONNECTION_STRING /
            //                           AZURE_SERVICE_BUS_CONNECTION_STRING /
            //                           SERVICEBUS_CONNECTION_STRING /
            //                           SERVICE_BUS_CONNECTION_STRING /
            //                           MessageBus__ServiceBusConnectionString /
            //                           ConnectionStrings__ServiceBus /
            //                           ServiceBus__ConnectionString
            //
            // AzureServiceBusManagedPolicy filters out non-Azure endpoints AND
            // placeholder strings (${...} / #{...} fail the managed-host check),
            // so we no longer need to gate on those manually.
            _serviceBusClient = ServiceBusClientFactory.Create(
                config,
                logger,
                new ServiceBusClientFactoryOptions
                {
                    ConfigurationSection = "MessageBus",
                    ClientLabel = "common-fabric-message-bus",
                    AdditionalConnectionStringConfigKeys = new[]
                    {
                        "MessageBus:ServiceBusConnectionString",
                        "ConnectionStrings:ServiceBus",
                        "Messaging:ServiceBus:ConnectionString",
                        "AzureServiceBus:ConnectionString",
                        "ServiceBus:ConnectionString",
                    },
                    FqdnEnvVars = new[]
                    {
                        "SERVICE_BUS_NAMESPACE_FQDN",
                        "AZURE_SERVICEBUS_FQDN",
                    },
                    ConnectionStringEnvVars = new[]
                    {
                        "AZURE_SERVICEBUS_CONNECTION_STRING",
                        "AZURE_SERVICE_BUS_CONNECTION_STRING",
                        "SERVICEBUS_CONNECTION_STRING",
                        "SERVICE_BUS_CONNECTION_STRING",
                        "MessageBus__ServiceBusConnectionString",
                        "ConnectionStrings__ServiceBus",
                        "ServiceBus__ConnectionString",
                    },
                });
            _isConnected = _serviceBusClient != null;

            if (_isConnected)
            {
                logger.LogInformation("MessageBus: Connected to Azure Service Bus");
            }
            else
            {
                // Fail-closed in Production (and any other non-Development env). Offline mode
                // silently turns publish/subscribe into no-ops, which is exactly the kind of
                // stub the KoreNet operating orders (AGENTS.md "Universal Rules") forbid:
                // "Do not silently suppress errors" and "no simulations, stubs, or placeholders".
                var envName =
                    Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT")
                    ?? Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT")
                    ?? config["Environment"]
                    ?? "Production";
                if (!string.Equals(envName, "Development", StringComparison.OrdinalIgnoreCase))
                {
                    const string msg =
                        "MessageBus: Azure Service Bus is not configured (no FQDN or managed "
                        + "connection string resolved). Refusing to start in offline mode outside "
                        + "of Development. Set SERVICE_BUS_NAMESPACE_FQDN (preferred) or one of "
                        + "the managed ConnectionString keys (e.g. MessageBus:ServiceBusConnectionString, "
                        + "ConnectionStrings:ServiceBus, AZURE_SERVICEBUS_CONNECTION_STRING, "
                        + "SERVICE_BUS_CONNECTION_STRING).";
                    logger.LogCritical(msg);
                    throw new InvalidOperationException(msg);
                }
                // Note on wording: in Development the constructor returns successfully (no throw),
                // but any subsequent PublishAsync / RequestAsync / SubscribeAsync call still throws
                // InvalidOperationException because _isConnected==false. The intent of "offline mode"
                // here is "the constructor will not fail-fast in Development" — it is NOT "publish
                // calls will silently no-op". A consumer that catches the throw can keep running
                // without a bus, but the bus call itself never silently succeeds.
                logger.LogWarning(
                    "MessageBus: No Azure Service Bus FQDN or managed connection string configured; " +
                    "constructor will not fail-fast in Development, but every publish/subscribe " +
                    "call will throw InvalidOperationException (no silent no-op). " +
                    "This mode is NOT permitted in Production and will throw on startup.");
            }
        }

        public Task PublishAsync<T>(string topic, T message) =>
            PublishCoreAsync(topic, message, Guid.NewGuid().ToString("N"));

        public Task PublishAsync<T>(string topic, T message, string messageId)
        {
            if (string.IsNullOrWhiteSpace(messageId) || messageId.Length > 128)
                throw new ArgumentException("messageId must be 1-128 characters.", nameof(messageId));
            return PublishCoreAsync(topic, message, messageId);
        }

        public Task<bool> TryPublishAsync<T>(string topic, T message, string? messageId = null) =>
            PublishCoreAsync(topic, message, string.IsNullOrWhiteSpace(messageId) ? Guid.NewGuid().ToString("N") : messageId);

        private async Task<bool> PublishCoreAsync<T>(string topic, T message, string messageId)
        {
            await _auditTrail.LogAsync("MessagePublished", new { topic, messageType = typeof(T).Name, messageId });

            if (!_isConnected || _serviceBusClient == null)
            {
                // Development-only branch (constructor rejects offline mode outside Development).
                // Surface as a hard failure to the caller instead of silently dropping the message.
                throw new InvalidOperationException(
                    $"MessageBus: cannot publish to topic '{topic}' "
                    + "because Azure Service Bus is not configured. Offline mode does not deliver messages.");
            }

            // Get or create sender for this queue/topic
            var sender = _senders.GetOrAdd(topic, queueName =>
                _serviceBusClient.CreateSender(queueName));

            var messageBody = JsonSerializer.Serialize(message);
            var encryptedMessage = await _encryption.EncryptAsync(messageBody);

            var serviceBusMessage = new ServiceBusMessage(encryptedMessage)
            {
                Subject = topic,
                ContentType = "application/json",
                MessageId = messageId
            };

            // PUB-05 audit chain: stamp correlationId/actorId/auditId/receiptId from the
            // pre-encryption payload, minting whatever the producer omitted.
            EventEnvelopeStamping.Apply(serviceBusMessage, message, "service:messagebus");

            try
            {
                await sender.SendMessageAsync(serviceBusMessage);
                Console.WriteLine($"MessageBus: Published message to Azure Service Bus queue: {topic}");
                return true;
            }
            catch (ServiceBusException ex) when (ex.Reason == ServiceBusFailureReason.MessagingEntityNotFound)
            {
                if (_continueOnMissingEntity
                    || topic.StartsWith("korenet.", StringComparison.OrdinalIgnoreCase))
                {
                    _logger.LogWarning(
                        ex,
                        "MessageBus: Service Bus entity '{Topic}' does not exist; publish skipped (sovereign tolerance).",
                        topic);
                    return false;
                }

                // Topic/queue missing on the broker is a configuration error, not a transient
                // failure. Surface it instead of silently dropping the message.
                throw new InvalidOperationException(
                    $"MessageBus: Service Bus entity '{topic}' does not exist. "
                    + "Create the topic/queue via Bicep/ARM/Azure Portal before publishing.", ex);
            }
        }

        public async Task<T?> RequestAsync<T>(string topic, object request) where T : class
        {
            await _auditTrail.LogAsync("MessageRequest", new { topic, requestType = request.GetType().Name });

            if (!_isConnected || _serviceBusClient == null)
            {
                throw new InvalidOperationException(
                    $"MessageBus: cannot send request to topic '{topic}' "
                    + "because Azure Service Bus is not configured. Offline mode does not deliver requests.");
            }

            var sender = _senders.GetOrAdd(topic, queueName =>
                _serviceBusClient.CreateSender(queueName));

            var messageBody = JsonSerializer.Serialize(request);
            var encryptedMessage = await _encryption.EncryptAsync(messageBody);

            var serviceBusMessage = new ServiceBusMessage(encryptedMessage)
            {
                Subject = topic,
                ContentType = "application/json",
                MessageId = $"REQ-{DateTime.UtcNow:yyyyMMddHHmmss}"
            };

            EventEnvelopeStamping.Apply(serviceBusMessage, request, "service:messagebus");

            await sender.SendMessageAsync(serviceBusMessage);
            Console.WriteLine($"MessageBus: Request sent to Azure Service Bus queue: {topic}");

            // Request-reply pattern: response is asynchronous via Service Bus; callers correlate
            // via reply topics rather than blocking here.
            return null;
        }

        public Task SubscribeAsync<T>(string topic, Func<T, Task> handler)
            => SubscribeCoreAsync(topic,
                () => _serviceBusClient!.CreateProcessor(topic, ProcessorOptions()), handler);

        /// <inheritdoc />
        public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler)
            => SubscribeCoreAsync($"{topic}/subscriptions/{subscription}",
                () => _serviceBusClient!.CreateProcessor(topic, subscription, ProcessorOptions()), handler);

        private static ServiceBusProcessorOptions ProcessorOptions() => new()
        {
            AutoCompleteMessages = false,
            MaxConcurrentCalls = 1,
            PrefetchCount = 10
        };

        private async Task SubscribeCoreAsync<T>(
            string entityPath, Func<ServiceBusProcessor> createProcessor, Func<T, Task> handler)
        {
            await _auditTrail.LogAsync("MessageSubscribed", new { entityPath, messageType = typeof(T).Name });

            if (!_isConnected || _serviceBusClient == null)
            {
                throw new InvalidOperationException(
                    $"MessageBus: cannot subscribe to '{entityPath}' "
                    + "because Azure Service Bus is not configured. Offline mode does not deliver messages.");
            }

            var processor = createProcessor();

            processor.ProcessMessageAsync += async args =>
            {
                try
                {
                    var encryptedMessage = args.Message.Body.ToString();
                    var decryptedMessage = await _encryption.DecryptAsync(encryptedMessage);
                    var message = JsonSerializer.Deserialize<T>(decryptedMessage);

                    if (message != null)
                    {
                        await handler(message);
                    }

                    await args.CompleteMessageAsync(args.Message);
                }
                catch (Exception ex)
                {
                    // Per AGENTS.md "Peek-Lock Receive Discipline": never silently complete a
                    // message we could not process. Abandon so the broker redelivers it; the
                    // bus will eventually dead-letter on max-delivery-count.
                    Console.WriteLine($"MessageBus: Error processing message from {entityPath}: {ex.Message}");
                    await args.AbandonMessageAsync(args.Message);
                }
            };

            processor.ProcessErrorAsync += args =>
            {
                Console.WriteLine($"MessageBus: Error in processor for {entityPath}: {args.Exception.Message}");
                return Task.CompletedTask;
            };

            try
            {
                await processor.StartProcessingAsync();
            }
            catch (ServiceBusException ex) when (ex.Reason == ServiceBusFailureReason.MessagingEntityNotFound)
            {
                throw new InvalidOperationException(
                    $"MessageBus: Service Bus entity '{entityPath}' does not exist. "
                    + "Create the topic/queue via Bicep/ARM/Azure Portal before subscribing.", ex);
            }
            _processors[entityPath] = processor;

            Console.WriteLine($"MessageBus: Subscribed to Azure Service Bus entity: {entityPath}");
        }

        public async Task PublishVaultOperationAsync(string vaultId, string operation, object data)
        {
            var certificates = _complianceService?.GetRegulatoryComplianceCertificates();
            var vaultMessage = new
            {
                VaultId = vaultId,
                Operation = operation,
                Data = data,
                Timestamp = DateTime.UtcNow,
                RegulatoryComplianceCertificates = certificates
            };

            await PublishAsync("vault.operations", vaultMessage);
        }

        public async Task PublishSecurityEventAsync(string eventType, object data)
        {
            var certificates = _complianceService?.GetRegulatoryComplianceCertificates();
            var securityMessage = new
            {
                EventType = eventType,
                Data = data,
                Timestamp = DateTime.UtcNow,
                Severity = "HIGH",
                RegulatoryComplianceCertificates = certificates
            };

            await PublishAsync("security.events", securityMessage);
        }

        public void Dispose()
        {
            // Dispose all processors
            foreach (var processor in _processors.Values)
            {
                try
                {
                    processor.StopProcessingAsync().GetAwaiter().GetResult();
                    processor.DisposeAsync().AsTask().GetAwaiter().GetResult();
                }
                catch (Exception ex)
                {
                    Console.WriteLine($"MessageBus: Error disposing processor: {ex.Message}");
                }
            }
            _processors.Clear();

            // Dispose all senders
            foreach (var sender in _senders.Values)
            {
                try
                {
                    sender.DisposeAsync().AsTask().GetAwaiter().GetResult();
                }
                catch (Exception ex)
                {
                    Console.WriteLine($"MessageBus: Error disposing sender: {ex.Message}");
                }
            }
            _senders.Clear();

            // Dispose the client
            _serviceBusClient?.DisposeAsync().AsTask().GetAwaiter().GetResult();
        }
    }
}
