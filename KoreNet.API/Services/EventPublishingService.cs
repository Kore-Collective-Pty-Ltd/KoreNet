using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IEventPublishingService
    {
        Task<EventPublishResult> PublishAsync(string topic, string eventType, object payload);
        Task<EventPublishResult> PublishWithFailoverAsync(string topic, string eventType, object payload);
    }

    /// <summary>
    /// PRODUCTION ENFORCEMENT: All event publishing goes through Azure Service Bus.
    /// No RabbitMQ, no in-cluster Redis pub/sub, no gRPC fallback.
    /// Azure-managed Redis is used for cache only, not as an event transport.
    /// </summary>
    public class EventPublishingService : IEventPublishingService, IAsyncDisposable
    {
        private readonly ILogger<EventPublishingService> _logger;
        private readonly ServiceBusClient? _client;

        public EventPublishingService(IConfiguration configuration, ILogger<EventPublishingService> logger)
        {
            _logger = logger;

            // (Slice G) Workload-Identity-first via ServiceBusClientFactory.  The factory
            // resolves "Events:ServiceBus:NamespaceFqdn" / env SERVICE_BUS_NAMESPACE_FQDN /
            // AZURE_SERVICEBUS_FQDN before falling back to any managed connection string.
            // It returns null when neither is configured (fail-closed).
            //
            // Custom retry policy preserved from pre-Slice-G manual construction
            // (MaxRetries=5, Delay=1s, MaxDelay=30s, explicit AmqpTcp transport).  Payment
            // event publishing tolerates more retries than the SDK default of 3.
            _client = ServiceBusClientFactory.Create(
                configuration,
                logger,
                new ServiceBusClientFactoryOptions
                {
                    ConfigurationSection = "Events:ServiceBus",
                    ClientLabel = "event-publishing",
                    AdditionalConnectionStringConfigKeys = new[]
                    {
                        "ServiceBus:ConnectionString",
                        "MessageBus:ServiceBusConnectionString",
                    },
                    ClientOptions = new ServiceBusClientOptions
                    {
                        TransportType = ServiceBusTransportType.AmqpTcp,
                        RetryOptions = new ServiceBusRetryOptions
                        {
                            Mode = ServiceBusRetryMode.Exponential,
                            MaxRetries = 5,
                            Delay = TimeSpan.FromSeconds(1),
                            MaxDelay = TimeSpan.FromSeconds(30),
                        },
                    },
                });

            if (_client is null)
            {
                _logger.LogWarning(
                    "EventPublishingService: No Workload-Identity FQDN and no managed connection string configured; " +
                    "event publishing disabled (fail-closed).");
            }
        }

        public async Task<EventPublishResult> PublishAsync(string topic, string eventType, object payload)
        {
            return await PublishWithFailoverAsync(topic, eventType, payload);
        }

        public async Task<EventPublishResult> PublishWithFailoverAsync(string topic, string eventType, object payload)
        {
            if (_client == null)
            {
                _logger.LogWarning("EventPublishingService: Service Bus not connected, cannot publish {EventType} to {Topic}", eventType, topic);
                return new EventPublishResult
                {
                    Success = false,
                    Tier = "AzureServiceBus",
                    ErrorMessage = "Service Bus connection not available (Workload Identity / managed connection string not configured)",
                    Timestamp = DateTime.UtcNow
                };
            }

            try
            {
                await using var sender = _client.CreateSender(topic);

                var messageBody = JsonSerializer.Serialize(new { eventType, payload, timestamp = DateTime.UtcNow });
                var message = new ServiceBusMessage(messageBody)
                {
                    Subject = eventType,
                    ContentType = "application/json",
                    MessageId = Guid.NewGuid().ToString()
                };

                message.ApplicationProperties["EventType"] = eventType;
                message.ApplicationProperties["Source"] = "KoreNet.API";
                message.ApplicationProperties["Timestamp"] = DateTime.UtcNow.ToString("O");
                global::Common.Fabric.Messaging.EventEnvelopeStamping.Apply(message, payload, "service:korenet-api");

                await sender.SendMessageAsync(message);

                _logger.LogInformation("Event {EventType} published to Azure Service Bus topic {Topic}", eventType, topic);
                return new EventPublishResult { Success = true, Tier = "AzureServiceBus", Timestamp = DateTime.UtcNow };
            }
            catch (ServiceBusException ex) when (ex.Reason == ServiceBusFailureReason.MessagingEntityNotFound)
            {
                _logger.LogWarning("EventPublishingService: Topic '{Topic}' not found in Azure Service Bus. Create it in Azure Portal.", topic);
                return new EventPublishResult
                {
                    Success = false,
                    Tier = "AzureServiceBus",
                    ErrorMessage = $"Topic '{topic}' not found: {ex.Message}",
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EventPublishingService: Failed to publish {EventType} to {Topic} via Azure Service Bus", eventType, topic);
                throw;
            }
        }

        public async ValueTask DisposeAsync()
        {
            if (_client != null)
            {
                await _client.DisposeAsync();
            }
        }
    }

    public class EventPublishResult
    {
        public bool Success { get; set; }
        public string Tier { get; set; } = "";
        public string ErrorMessage { get; set; } = "";
        public DateTime Timestamp { get; set; }
    }
}
