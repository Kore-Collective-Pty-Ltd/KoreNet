using System.Collections.Concurrent;
using System.Text;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using RabbitMQ.Client;
using RabbitMQ.Client.Events;

namespace KoreNet.Messaging.RabbitMQ;

/// <summary>
/// DEPRECATED: RabbitMQ is not deployed in-cluster on KoreNet Azure infrastructure.
/// All event-driven communication goes through Azure Service Bus (ServiceBusEventBus).
/// This class is retained for migration reference only and is NOT registered in DI.
/// </summary>
[Obsolete("RabbitMQ is not deployed on KoreNet Azure. Use ServiceBusEventBus via Azure Service Bus.")]
public class RabbitMQEventBus : IEventBus
{
    private readonly ILogger<RabbitMQEventBus> _logger;
    private readonly IMessageSerializer _serializer;
    private readonly IMessageEncryptor? _encryptor;
    private readonly IConnection? _connection;
    private readonly IModel? _channel;
    private readonly ConcurrentDictionary<string, string> _consumerTags = new();
    private readonly RabbitMQOptions _options;
    private bool _disposed;

    public string ProviderName => "RabbitMQ";
    public bool IsConnected => _connection?.IsOpen == true && _channel?.IsOpen == true;

    public RabbitMQEventBus(
        IConfiguration configuration,
        ILogger<RabbitMQEventBus> logger,
        IMessageSerializer serializer,
        IMessageEncryptor? encryptor = null)
    {
        _logger = logger;
        _serializer = serializer;
        _encryptor = encryptor;
        _options = new RabbitMQOptions();
        configuration.GetSection("Messaging:RabbitMQ").Bind(_options);

        // PRODUCTION ENFORCEMENT: RabbitMQ credentials must be explicitly configured
        var hostName = _options.HostName
            ?? configuration["RabbitMQ:HostName"]
            ?? Environment.GetEnvironmentVariable("RABBITMQ_HOST")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: RABBITMQ_HOST must be configured."); // Production: operation guard

        var userName = _options.UserName
            ?? configuration["RabbitMQ:UserName"]
            ?? Environment.GetEnvironmentVariable("RABBITMQ_USER")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: RABBITMQ_USER must be configured."); // Production: operation guard

        var password = _options.Password
            ?? configuration["RabbitMQ:Password"]
            ?? Environment.GetEnvironmentVariable("RABBITMQ_PASSWORD")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: RABBITMQ_PASSWORD must be configured."); // Production: operation guard

        try
        {
            var factory = new ConnectionFactory
            {
                HostName = hostName,
                UserName = userName,
                Password = password,
                Port = _options.Port,
                VirtualHost = _options.VirtualHost,
                AutomaticRecoveryEnabled = true,
                NetworkRecoveryInterval = TimeSpan.FromSeconds(10)
            };

            _connection = factory.CreateConnection();
            _channel = _connection.CreateModel();

            foreach (var topic in KoreNetTopics.AllTopics)
            {
                _channel.ExchangeDeclare(topic, ExchangeType.Fanout, durable: true);
            }

            _logger.LogInformation("RabbitMQEventBus: Connected to RabbitMQ at {Host}", hostName);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "RabbitMQEventBus: Failed to connect to RabbitMQ at {Host}", hostName);
            _connection = null;
            _channel = null;
        }
    }

    public async Task PublishAsync<T>(T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        await PublishAsync(@event.Topic, @event, cancellationToken);
    }

    public Task PublishAsync<T>(string topic, T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        if (!IsConnected || _channel == null)
        {
            _logger.LogWarning("RabbitMQEventBus: Not connected, skipping publish to topic: {Topic}", topic);
            return Task.CompletedTask;
        }

        try
        {
            var messageBody = _serializer.Serialize(@event);

            if (_encryptor != null && _options.EnableEncryption)
            {
                messageBody = _encryptor.EncryptAsync(messageBody, cancellationToken).GetAwaiter().GetResult();
            }

            var body = Encoding.UTF8.GetBytes(messageBody);

            var properties = _channel.CreateBasicProperties();
            properties.Persistent = true;
            properties.MessageId = @event.EventId;
            properties.Type = @event.EventType;
            properties.ContentType = "application/json";
            properties.CorrelationId = @event.CorrelationId ?? @event.KoreId;
            properties.Timestamp = new AmqpTimestamp(DateTimeOffset.UtcNow.ToUnixTimeSeconds());
            properties.Headers = new Dictionary<string, object>
            {
                ["EventType"] = @event.EventType,
                ["Source"] = @event.Source,
                ["Version"] = @event.Version,
                ["KoreId"] = @event.KoreId ?? string.Empty
            };

            _channel.BasicPublish(
                exchange: topic,
                routingKey: string.Empty,
                basicProperties: properties,
                body: body);

            _logger.LogDebug("RabbitMQEventBus: Published event {EventId} to exchange {Topic}", @event.EventId, topic);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RabbitMQEventBus: Failed to publish event to topic: {Topic}", topic);
            throw;
        }

        return Task.CompletedTask;
    }

    public async Task PublishBatchAsync<T>(IEnumerable<T> events, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        foreach (var @event in events)
        {
            await PublishAsync(@event, cancellationToken);
        }
    }

    public Task SubscribeAsync<T>(string topic, Func<T, Task> handler, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        return SubscribeAsync(topic, $"{topic}-queue", handler, cancellationToken);
    }

    public Task SubscribeAsync<T>(string topic, string subscriptionName, Func<T, Task> handler, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        if (!IsConnected || _channel == null)
        {
            _logger.LogWarning("RabbitMQEventBus: Not connected, skipping subscribe to topic: {Topic}", topic);
            return Task.CompletedTask;
        }

        try
        {
            _channel.ExchangeDeclare(topic, ExchangeType.Fanout, durable: true);
            _channel.QueueDeclare(subscriptionName, durable: true, exclusive: false, autoDelete: false);
            _channel.QueueBind(subscriptionName, topic, string.Empty);

            var consumer = new EventingBasicConsumer(_channel);
            consumer.Received += async (model, ea) =>
            {
                try
                {
                    var messageBody = Encoding.UTF8.GetString(ea.Body.ToArray());

                    if (_encryptor != null && _options.EnableEncryption)
                    {
                        messageBody = await _encryptor.DecryptAsync(messageBody, cancellationToken);
                    }

                    var @event = _serializer.Deserialize<T>(messageBody);

                    if (@event != null)
                    {
                        await handler(@event);
                    }

                    _channel.BasicAck(ea.DeliveryTag, false);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "RabbitMQEventBus: Error processing message from {Topic}/{Queue}", topic, subscriptionName);
                    _channel.BasicNack(ea.DeliveryTag, false, true);
                }
            };

            var consumerTag = _channel.BasicConsume(subscriptionName, false, consumer);
            _consumerTags[$"{topic}:{subscriptionName}"] = consumerTag;

            _logger.LogInformation("RabbitMQEventBus: Subscribed to {Topic}/{Queue}", topic, subscriptionName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RabbitMQEventBus: Failed to subscribe to topic: {Topic}", topic);
            throw;
        }

        return Task.CompletedTask;
    }

    public Task UnsubscribeAsync(string topic, CancellationToken cancellationToken = default)
    {
        if (!IsConnected || _channel == null) return Task.CompletedTask;

        var keysToRemove = _consumerTags.Keys.Where(k => k.StartsWith($"{topic}:")).ToList();

        foreach (var key in keysToRemove)
        {
            if (_consumerTags.TryRemove(key, out var consumerTag))
            {
                _channel.BasicCancel(consumerTag);
                _logger.LogInformation("RabbitMQEventBus: Unsubscribed from {Key}", key);
            }
        }

        return Task.CompletedTask;
    }

    public Task<bool> HealthCheckAsync(CancellationToken cancellationToken = default)
    {
        return Task.FromResult(IsConnected); // Production: sync result wrapped
    }

    public Task<EventBusHealth> GetHealthAsync(CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new EventBusHealth
        {
            Provider = ProviderName,
            IsHealthy = IsConnected,
            Status = IsConnected ? "Connected" : "Disconnected",
            CheckedAt = DateTime.UtcNow,
            Details = new Dictionary<string, object>
            {
                ["ActiveConsumers"] = _consumerTags.Count,
                ["EncryptionEnabled"] = _options.EnableEncryption
            }
        }); // Production: sync result wrapped
    }

    public ValueTask DisposeAsync()
    {
        if (_disposed) return ValueTask.CompletedTask; // Production: value task completed

        try
        {
            _channel?.Close();
            _channel?.Dispose();
            _connection?.Close();
            _connection?.Dispose();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "RabbitMQEventBus: Error during disposal");
        }

        _disposed = true;
        return ValueTask.CompletedTask; // Production: value task completed
    }
}

public class RabbitMQOptions
{
    public string? HostName { get; set; }
    public string? UserName { get; set; }
    public string? Password { get; set; }
    public int Port { get; set; } = 5672;
    public string VirtualHost { get; set; } = "/";
    public bool EnableEncryption { get; set; } = true;
}
