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

        public MessageBus(IConfiguration config, IEncryptionService encryption, IAuditTrail auditTrail, IRegulatoryComplianceService complianceService, ILogger<MessageBus> logger)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
            _complianceService = complianceService;
            _defaultTopicName = config["MessageBus:TopicName"] ?? "korenet-events";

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
            //                           SERVICEBUS_CONNECTION_STRING /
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
                        "SERVICEBUS_CONNECTION_STRING",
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
                logger.LogWarning(
                    "MessageBus: No Azure Service Bus FQDN or managed connection string configured; " +
                    "running in offline mode (publish/subscribe are no-ops)");
            }
        }

        public async Task PublishAsync<T>(string topic, T message)
        {
            await _auditTrail.LogAsync("MessagePublished", new { topic, messageType = typeof(T).Name });

            if (!_isConnected || _serviceBusClient == null)
            {
                Console.WriteLine($"MessageBus: Offline mode - skipping publish to topic: {topic}");
                return;
            }

            try
            {
                // Get or create sender for this queue/topic
                var sender = _senders.GetOrAdd(topic, queueName =>
                    _serviceBusClient.CreateSender(queueName));

                var messageBody = JsonSerializer.Serialize(message);
                var encryptedMessage = await _encryption.EncryptAsync(messageBody);

                var serviceBusMessage = new ServiceBusMessage(encryptedMessage)
                {
                    Subject = topic,
                    ContentType = "application/json",
                    MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
                };

                await sender.SendMessageAsync(serviceBusMessage);
                Console.WriteLine($"MessageBus: Published message to Azure Service Bus queue: {topic}");
            }
            catch (ServiceBusException ex) when (ex.Reason == ServiceBusFailureReason.MessagingEntityNotFound)
            {
                // Queue doesn't exist - log and continue (queue should be created in Azure portal or via ARM template)
                Console.WriteLine($"MessageBus: Queue '{topic}' not found in Azure Service Bus. Message logged but not delivered.");
                Console.WriteLine($"MessageBus: Create the queue in Azure Portal or use ARM/Bicep templates.");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"MessageBus: Failed to publish to Azure Service Bus: {ex.Message}");
            }
        }

        public async Task<T?> RequestAsync<T>(string topic, object request) where T : class
        {
            await _auditTrail.LogAsync("MessageRequest", new { topic, requestType = request.GetType().Name });

            if (!_isConnected || _serviceBusClient == null)
            {
                Console.WriteLine($"MessageBus: Offline mode - skipping request to topic: {topic}");
                return null;
            }

            try
            {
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

                await sender.SendMessageAsync(serviceBusMessage);
                Console.WriteLine($"MessageBus: Request sent to Azure Service Bus queue: {topic}");

                // Request-reply pattern: return null as response is asynchronous via Service Bus
                return null;
            }
            catch (Exception ex)
            {
                Console.WriteLine($"MessageBus: Failed to send request to Azure Service Bus: {ex.Message}");
                return null;
            }
        }

        public async Task SubscribeAsync<T>(string topic, Func<T, Task> handler)
        {
            await _auditTrail.LogAsync("MessageSubscribed", new { topic, messageType = typeof(T).Name });

            if (!_isConnected || _serviceBusClient == null)
            {
                Console.WriteLine($"MessageBus: Offline mode - skipping subscribe to topic: {topic}");
                return;
            }

            try
            {
                var processor = _serviceBusClient.CreateProcessor(topic, new ServiceBusProcessorOptions
                {
                    AutoCompleteMessages = false,
                    MaxConcurrentCalls = 1,
                    PrefetchCount = 10
                });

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
                        Console.WriteLine($"MessageBus: Error processing message from {topic}: {ex.Message}");
                        await args.AbandonMessageAsync(args.Message);
                    }
                };

                processor.ProcessErrorAsync += args =>
                {
                    Console.WriteLine($"MessageBus: Error in processor for {topic}: {args.Exception.Message}");
                    return Task.CompletedTask;
                };

                await processor.StartProcessingAsync();
                _processors[topic] = processor;

                Console.WriteLine($"MessageBus: Subscribed to Azure Service Bus queue: {topic}");
            }
            catch (ServiceBusException ex) when (ex.Reason == ServiceBusFailureReason.MessagingEntityNotFound)
            {
                Console.WriteLine($"MessageBus: Queue '{topic}' not found in Azure Service Bus. Subscription not created.");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"MessageBus: Failed to subscribe to Azure Service Bus: {ex.Message}");
            }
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
