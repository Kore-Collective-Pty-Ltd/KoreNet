using System;
using System.Collections.Generic;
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
                throw new InvalidOperationException("Service Bus not connected");
            }

            try
            {
                var destination = ResolveDestination(topic);
                var sender = _senders.GetOrAdd(destination, name => _client.CreateSender(name));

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

        private string ResolveDestination(string topic)
        {
            if (ServiceBusTopics.Contains(topic))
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
            return Task.FromResult(_isConnected && _client != null);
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
