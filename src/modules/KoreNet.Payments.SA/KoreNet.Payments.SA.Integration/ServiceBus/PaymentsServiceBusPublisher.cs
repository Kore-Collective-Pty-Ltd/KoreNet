using System.Text.Json;
using Azure.Messaging.ServiceBus;
using KoreNet.Payments.SA.Infrastructure.Outbox;
using KoreNet.Persistence.Postgres.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Integration.ServiceBus;

public sealed class PaymentsServiceBusPublisher : IOutboxMessagePublisher, IAsyncDisposable
{
    private readonly ILogger<PaymentsServiceBusPublisher> _logger;
    private readonly ServiceBusClient? _client;
    private readonly Dictionary<string, ServiceBusSender> _senders = new();
    private bool _disposed;

    public PaymentsServiceBusPublisher(
        IConfiguration configuration,
        ILogger<PaymentsServiceBusPublisher> logger)
    {
        _logger = logger;

        var connectionString = configuration.GetConnectionString("ServiceBus")
            ?? configuration["Messaging:ServiceBus:ConnectionString"]
            ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

        if (!string.IsNullOrEmpty(connectionString))
        {
            _client = new ServiceBusClient(connectionString, new ServiceBusClientOptions
            {
                TransportType = ServiceBusTransportType.AmqpTcp,
                RetryOptions = new ServiceBusRetryOptions
                {
                    Mode = ServiceBusRetryMode.Exponential,
                    MaxRetries = 5,
                    Delay = TimeSpan.FromSeconds(1),
                    MaxDelay = TimeSpan.FromSeconds(30)
                }
            });
            _logger.LogInformation("PaymentsServiceBusPublisher: Connected to Azure Service Bus");
        }
        else
        {
            _logger.LogWarning("PaymentsServiceBusPublisher: No connection string configured");
        }
    }

    public async Task PublishAsync(OutboxMessage message, CancellationToken ct = default)
    {
        if (_client is null)
        {
            _logger.LogWarning("PaymentsServiceBusPublisher: Not connected, cannot publish message {MessageId}", message.Id);
            throw new InvalidOperationException("Service Bus not connected");
        }

        var sender = GetOrCreateSender(message.Topic);

        var serviceBusMessage = new ServiceBusMessage(message.Payload)
        {
            MessageId = message.Id.ToString(),
            Subject = message.EventType,
            ContentType = "application/json",
            CorrelationId = message.CorrelationId ?? message.Id.ToString()
        };

        serviceBusMessage.ApplicationProperties["EventType"] = message.EventType;
        serviceBusMessage.ApplicationProperties["TenantId"] = message.TenantId.ToString();
        serviceBusMessage.ApplicationProperties["Source"] = "KoreNet.Payments.SA";
        serviceBusMessage.ApplicationProperties["Version"] = "7777.7.7";
        serviceBusMessage.ApplicationProperties["Timestamp"] = message.CreatedAt.ToString("O");

        if (message.KoreId is not null)
            serviceBusMessage.ApplicationProperties["KoreId"] = message.KoreId;

        if (message.IdempotencyKey is not null)
            serviceBusMessage.ApplicationProperties["IdempotencyKey"] = message.IdempotencyKey;

        await sender.SendMessageAsync(serviceBusMessage, ct);

        _logger.LogDebug(
            "Published outbox message {MessageId} to topic {Topic} EventType={EventType}",
            message.Id, message.Topic, message.EventType);
    }

    private ServiceBusSender GetOrCreateSender(string topic)
    {
        if (!_senders.TryGetValue(topic, out var sender))
        {
            sender = _client!.CreateSender(topic);
            _senders[topic] = sender;
        }
        return sender;
    }

    public async ValueTask DisposeAsync()
    {
        if (_disposed) return;

        foreach (var sender in _senders.Values)
        {
            await sender.DisposeAsync();
        }
        _senders.Clear();

        if (_client is not null)
        {
            await _client.DisposeAsync();
        }

        _disposed = true;
    }
}
