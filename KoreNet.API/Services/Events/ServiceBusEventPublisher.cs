using System;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Messaging
{
    public class ServiceBusEventPublisher : IEventPublisher, IDisposable
    {
        private readonly ILogger<ServiceBusEventPublisher> _logger;
        private readonly ServiceBusClient? _client;
        private readonly string _defaultQueueName;
        private readonly bool _isConnected;
        private readonly System.Collections.Concurrent.ConcurrentDictionary<string, ServiceBusSender> _senders = new();

        public ServiceBusEventPublisher(IConfiguration config, ILogger<ServiceBusEventPublisher> logger)
        {
            _logger = logger;
            _defaultQueueName = config["Events:ServiceBus:DefaultQueue"] ?? "korenet.events";

            try
            {
                var connectionString = config["Events:ServiceBus:ConnectionString"]
                    ?? config["ServiceBus:ConnectionString"]
                    ?? config["MessageBus:ServiceBusConnectionString"]
                    ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

                if (!string.IsNullOrEmpty(connectionString))
                {
                    _client = new ServiceBusClient(connectionString);
                    _isConnected = true;
                    _logger.LogInformation("ServiceBusEventPublisher: Connected to Azure Service Bus successfully");
                }
                else
                {
                    _logger.LogWarning("ServiceBusEventPublisher: No Azure Service Bus connection string found");
                    _client = null;
                    _isConnected = false;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "ServiceBusEventPublisher: Failed to connect to Azure Service Bus on startup");
                _client = null;
                _isConnected = false;
            }
        }

        public async Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            if (!_isConnected || _client == null)
            {
                _logger.LogWarning("ServiceBusEventPublisher: Not connected, skipping publish for topic: {Topic}", topic);
                throw new InvalidOperationException("Service Bus not connected"); // Production: operation guard
            }

            try
            {
                var queueName = NormalizeQueueName(topic);
                var sender = _senders.GetOrAdd(queueName, name => _client.CreateSender(name));

                var body = JsonSerializer.Serialize(payload);
                var message = new ServiceBusMessage(Encoding.UTF8.GetBytes(body))
                {
                    Subject = topic,
                    ContentType = "application/json",
                    MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
                };

                await sender.SendMessageAsync(message, ct);
                _logger.LogDebug("ServiceBusEventPublisher: Published message to queue: {Queue}, topic: {Topic}", queueName, topic);
            }
            catch (ServiceBusException ex) when (ex.Reason == ServiceBusFailureReason.MessagingEntityNotFound)
            {
                _logger.LogWarning("ServiceBusEventPublisher: Queue '{Topic}' not found. Create it in Azure Portal.", topic);
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "ServiceBusEventPublisher: Failed to publish to topic: {Topic}", topic);
                throw;
            }
        }

        private string NormalizeQueueName(string topic)
        {
            // Map topic patterns to queue names
            // e.g., "vault.transfer.created" -> "korenet.vault.events"
            // e.g., "bank.transfer.completed" -> "korenet.bank.events"
            // e.g., "compliance.check.passed" -> "korenet.cloudpliance.events"
            // e.g., "settlement.completed" -> "korenet.settlement.events"
            
            if (topic.StartsWith("vault.")) return "korenet.vault.events";
            if (topic.StartsWith("bank.")) return "korenet.bank.events";
            if (topic.StartsWith("compliance.")) return "korenet.cloudpliance.events";
            if (topic.StartsWith("settlement.")) return "korenet.settlement.events";
            if (topic.StartsWith("gbcc.")) return topic; // GBCC topics use their own queues
            if (topic.StartsWith("treasury.")) return topic; // Treasury topics use their own queues
            
            return _defaultQueueName;
        }

        public Task<bool> HealthAsync(CancellationToken ct = default)
        {
            return Task.FromResult(_isConnected && _client != null); // Production: sync result wrapped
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
                _client?.DisposeAsync().AsTask().GetAwaiter().GetResult();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "ServiceBusEventPublisher: Error disposing client");
            }
        }
    }
}
