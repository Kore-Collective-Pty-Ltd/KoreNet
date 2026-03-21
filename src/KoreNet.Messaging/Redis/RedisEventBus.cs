using System.Collections.Concurrent;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.Messaging.Redis;

/// <summary>
/// DEPRECATED: Redis pub/sub is not used as an event transport on KoreNet Azure.
/// Azure-managed Redis (korenet-redis.redis.cache.windows.net:6380) is used for cache only.
/// All event-driven communication goes through Azure Service Bus (ServiceBusEventBus).
/// This class is retained for migration reference only and is NOT registered in DI.
/// </summary>
[Obsolete("Redis pub/sub is not an event transport on KoreNet Azure. Use ServiceBusEventBus. Azure Redis is cache-only.")]
public class RedisEventBus : IEventBus
{
    private readonly ILogger<RedisEventBus> _logger;
    private readonly IMessageSerializer _serializer;
    private readonly IMessageEncryptor? _encryptor;
    private readonly IConnectionMultiplexer? _connection;
    private readonly ISubscriber? _subscriber;
    private readonly ConcurrentDictionary<string, ChannelMessageQueue> _subscriptions = new();
    private readonly RedisEventBusOptions _options;
    private bool _disposed;

    public string ProviderName => "Redis";
    public bool IsConnected => _connection?.IsConnected == true;

    public RedisEventBus(
        IConfiguration configuration,
        ILogger<RedisEventBus> logger,
        IMessageSerializer serializer,
        IMessageEncryptor? encryptor = null)
    {
        _logger = logger;
        _serializer = serializer;
        _encryptor = encryptor;
        _options = new RedisEventBusOptions();
        configuration.GetSection("Messaging:Redis").Bind(_options);

        // PRODUCTION ENFORCEMENT: Redis connection must be configured - no localhost fallback
        var connectionString = _options.ConnectionString
            ?? configuration["Redis:ConnectionString"]
            ?? Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Redis:ConnectionString or REDIS_CONNECTION_STRING must be configured. No localhost fallback allowed."); // Production: operation guard

        try
        {
            var configOptions = ConfigurationOptions.Parse(connectionString);
            configOptions.AbortOnConnectFail = false;
            configOptions.ConnectRetry = 5;
            configOptions.ConnectTimeout = 10000;
            configOptions.SyncTimeout = 5000;

            _connection = ConnectionMultiplexer.Connect(configOptions);
            _subscriber = _connection.GetSubscriber();

            _logger.LogInformation("RedisEventBus: Connected to Redis at {Connection}", connectionString);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "RedisEventBus: Failed to connect to Redis at {Connection}", connectionString);
            _connection = null;
            _subscriber = null;
        }
    }

    public async Task PublishAsync<T>(T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        await PublishAsync(@event.Topic, @event, cancellationToken);
    }

    public async Task PublishAsync<T>(string topic, T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        if (!IsConnected || _subscriber == null)
        {
            _logger.LogWarning("RedisEventBus: Not connected, skipping publish to topic: {Topic}", topic);
            return;
        }

        try
        {
            var messageBody = _serializer.Serialize(@event);

            if (_encryptor != null && _options.EnableEncryption)
            {
                messageBody = await _encryptor.EncryptAsync(messageBody, cancellationToken);
            }

            var channel = new RedisChannel($"korenet:{topic}", RedisChannel.PatternMode.Literal);
            await _subscriber.PublishAsync(channel, messageBody);

            _logger.LogDebug("RedisEventBus: Published event {EventId} to channel {Topic}", @event.EventId, topic);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RedisEventBus: Failed to publish event to topic: {Topic}", topic);
            throw;
        }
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
        return SubscribeAsync(topic, topic, handler, cancellationToken);
    }

    public async Task SubscribeAsync<T>(string topic, string subscriptionName, Func<T, Task> handler, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        if (!IsConnected || _subscriber == null)
        {
            _logger.LogWarning("RedisEventBus: Not connected, skipping subscribe to topic: {Topic}", topic);
            return;
        }

        try
        {
            var channel = new RedisChannel($"korenet:{topic}", RedisChannel.PatternMode.Literal);
            var subscriptionKey = $"{topic}:{subscriptionName}";

            if (_subscriptions.ContainsKey(subscriptionKey))
            {
                _logger.LogWarning("RedisEventBus: Already subscribed to {Topic}", topic);
                return;
            }

            var queue = await _subscriber.SubscribeAsync(channel);
            _subscriptions[subscriptionKey] = queue;

            _ = Task.Run(async () =>
            {
                await foreach (var message in queue)
                {
                    try
                    {
                        var messageBody = message.Message.ToString();

                        if (_encryptor != null && _options.EnableEncryption)
                        {
                            messageBody = await _encryptor.DecryptAsync(messageBody, cancellationToken);
                        }

                        var @event = _serializer.Deserialize<T>(messageBody);

                        if (@event != null)
                        {
                            await handler(@event);
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "RedisEventBus: Error processing message from {Topic}", topic);
                    }
                }
            }, cancellationToken);

            _logger.LogInformation("RedisEventBus: Subscribed to {Topic}", topic);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RedisEventBus: Failed to subscribe to topic: {Topic}", topic);
            throw;
        }
    }

    public async Task UnsubscribeAsync(string topic, CancellationToken cancellationToken = default)
    {
        if (!IsConnected || _subscriber == null) return;

        var keysToRemove = _subscriptions.Keys.Where(k => k.StartsWith($"{topic}:")).ToList();

        foreach (var key in keysToRemove)
        {
            if (_subscriptions.TryRemove(key, out var queue))
            {
                await queue.UnsubscribeAsync();
                _logger.LogInformation("RedisEventBus: Unsubscribed from {Key}", key);
            }
        }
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
                ["ActiveSubscriptions"] = _subscriptions.Count,
                ["EncryptionEnabled"] = _options.EnableEncryption
            }
        }); // Production: sync result wrapped
    }

    public async ValueTask DisposeAsync()
    {
        if (_disposed) return;

        foreach (var subscription in _subscriptions.Values)
        {
            try
            {
                await subscription.UnsubscribeAsync();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "RedisEventBus: Error unsubscribing during disposal");
            }
        }
        _subscriptions.Clear();

        _connection?.Dispose();
        _disposed = true;
    }
}

public class RedisEventBusOptions
{
    public string? ConnectionString { get; set; }
    public bool EnableEncryption { get; set; } = true;
}
