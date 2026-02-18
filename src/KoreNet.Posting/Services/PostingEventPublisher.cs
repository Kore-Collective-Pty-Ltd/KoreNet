using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using RabbitMQ.Client;
using StackExchange.Redis;
using KoreNet.Posting.Events;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace KoreNet.Posting.Services;

/// <summary>
/// Event publisher for posting events with three-tier failover:
/// Primary: Azure Service Bus
/// Secondary: Redis Pub/Sub (Azure Cache for Redis)
/// Tertiary: RabbitMQ (disabled by default - legacy)
/// 
/// Version: 7.7.7 - Bank-Grade Event Publishing
/// </summary>
public class PostingEventPublisher : IPostingEventPublisher, IDisposable
{
    private readonly ILogger<PostingEventPublisher> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ILickSigner _lickSigner;
    private readonly IConfiguration _configuration;

    private readonly string _rabbitMqConnectionString;
    private readonly string _redisConnectionString;
    private readonly string _serviceBusConnectionString;
    private readonly string _exchangeName = "korenet.posting.events";
    private readonly string _redisChannel = "korenet:posting:events";
    private readonly string _serviceBusTopicName = "korenet-posting-events";

    private IConnection? _rabbitConnection;
    private IModel? _rabbitChannel;
    private ConnectionMultiplexer? _redisConnection;
    private ServiceBusClient? _serviceBusClient;
    private ServiceBusSender? _serviceBusSender;

    private bool _rabbitMqAvailable;
    private bool _redisAvailable;
    private bool _serviceBusAvailable;

    public PostingEventPublisher(
        ILogger<PostingEventPublisher> logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _configuration = configuration;

        // PRODUCTION ENFORCEMENT: Azure Service Bus is the primary messaging provider
        _serviceBusConnectionString = configuration["ServiceBus:ConnectionString"] 
            ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING") 
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: ServiceBus connection string must be configured for PostingEventPublisher.");
        
        // Azure Cache for Redis - secondary failover channel
        _redisConnectionString = configuration["Redis:ConnectionString"] 
            ?? Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING") 
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Redis connection string must be configured for PostingEventPublisher.");
        
        // RabbitMQ disabled - migrated to Azure Service Bus
        _rabbitMqConnectionString = configuration["RabbitMQ:ConnectionString"] 
            ?? Environment.GetEnvironmentVariable("RABBITMQ_CONNECTION_STRING") 
            ?? string.Empty;

        InitializeConnections();
    }

    private void InitializeConnections()
    {
        InitializeServiceBus();
        InitializeRedis();
        InitializeRabbitMq();

        _logger.LogInformation(
            "PostingEventPublisher initialized - RabbitMQ: {RabbitMq}, Redis: {Redis}, ServiceBus: {ServiceBus}",
            _rabbitMqAvailable, _redisAvailable, _serviceBusAvailable);
    }

    private void InitializeRabbitMq()
    {
        if (string.IsNullOrEmpty(_rabbitMqConnectionString))
        {
            _rabbitMqAvailable = false;
            _logger.LogInformation("RabbitMQ disabled (migrated to Azure Service Bus)");
            return;
        }

        try
        {
            var factory = new ConnectionFactory
            {
                Uri = new Uri(_rabbitMqConnectionString),
                AutomaticRecoveryEnabled = true,
                NetworkRecoveryInterval = TimeSpan.FromSeconds(10)
            };

            _rabbitConnection = factory.CreateConnection();
            _rabbitChannel = _rabbitConnection.CreateModel();

            _rabbitChannel.ExchangeDeclare(
                exchange: _exchangeName,
                type: ExchangeType.Topic,
                durable: true,
                autoDelete: false);

            _rabbitMqAvailable = true;
            _logger.LogInformation("RabbitMQ connection established for posting events");
        }
        catch (Exception ex)
        {
            _rabbitMqAvailable = false;
            _logger.LogWarning(ex, "RabbitMQ connection failed, will use fallback channels");
        }
    }

    private void InitializeRedis()
    {
        try
        {
            var options = ConfigurationOptions.Parse(_redisConnectionString);
            options.AbortOnConnectFail = false;
            options.ConnectTimeout = 5000;
            options.SyncTimeout = 5000;

            _redisConnection = ConnectionMultiplexer.Connect(options);
            _redisAvailable = _redisConnection.IsConnected;

            if (_redisAvailable)
            {
                _logger.LogInformation("Redis connection established for posting events");
            }
        }
        catch (Exception ex)
        {
            _redisAvailable = false;
            _logger.LogWarning(ex, "Redis connection failed, will use fallback channels");
        }
    }

    private void InitializeServiceBus()
    {
        try
        {
            if (!string.IsNullOrEmpty(_serviceBusConnectionString))
            {
                _serviceBusClient = new ServiceBusClient(_serviceBusConnectionString);
                _serviceBusSender = _serviceBusClient.CreateSender(_serviceBusTopicName);
                _serviceBusAvailable = true;
                _logger.LogInformation("Azure Service Bus connection established for posting events");
            }
            else
            {
                _serviceBusAvailable = false;
                _logger.LogWarning("Azure Service Bus connection string not configured");
            }
        }
        catch (Exception ex)
        {
            _serviceBusAvailable = false;
            _logger.LogWarning(ex, "Azure Service Bus connection failed");
        }
    }

    public async Task<EventPublishResult> PublishAsync<T>(T eventData, CancellationToken ct = default) where T : PostingEventBase
    {
        var result = new EventPublishResult
        {
            EventId = eventData.EventId,
            PublishedAtUtc = DateTime.UtcNow
        };

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var payload = JsonSerializer.Serialize(eventData);
        eventData.LickSignature = _lickSigner.Sign(payload, timestamp);

        await _auditTrail.LogAsync("Posting.EventPublish.Attempt", new
        {
            eventData.EventId,
            eventData.EventType,
            timestamp
        });

        if (_serviceBusAvailable && await TryPublishToServiceBusAsync(eventData, payload, ct))
        {
            result.Success = true;
            result.SuccessfulChannel = "ServiceBus";
            result.Channel = "ServiceBus";
            await LogSuccessfulPublish(eventData, "ServiceBus");
            return result;
        }

        result.FailedChannels.Add("ServiceBus");

        if (_redisAvailable && await TryPublishToRedisAsync(eventData, payload, ct))
        {
            result.Success = true;
            result.SuccessfulChannel = "Redis";
            result.Channel = "Redis";
            await LogSuccessfulPublish(eventData, "Redis");
            return result;
        }

        result.FailedChannels.Add("Redis");

        if (_rabbitMqAvailable && await TryPublishToRabbitMqAsync(eventData, payload, ct))
        {
            result.Success = true;
            result.SuccessfulChannel = "RabbitMQ";
            result.Channel = "RabbitMQ";
            await LogSuccessfulPublish(eventData, "RabbitMQ");
            return result;
        }

        result.FailedChannels.Add("RabbitMQ");
        result.Success = false;
        result.ErrorMessage = "All event publishing channels failed";

        await _auditTrail.LogAsync("Posting.EventPublish.AllChannelsFailed", new
        {
            eventData.EventId,
            eventData.EventType,
            failedChannels = result.FailedChannels
        });

        _logger.LogError("Failed to publish posting event {EventId} to any channel", eventData.EventId);
        return result;
    }

    private async Task<bool> TryPublishToRabbitMqAsync<T>(T eventData, string payload, CancellationToken ct) where T : PostingEventBase
    {
        try
        {
            if (_rabbitChannel == null || !_rabbitChannel.IsOpen)
            {
                InitializeRabbitMq();
                if (!_rabbitMqAvailable) return false;
            }

            var routingKey = $"posting.{eventData.EventType.ToLowerInvariant().Replace(".", "_")}";
            var body = System.Text.Encoding.UTF8.GetBytes(payload);

            var properties = _rabbitChannel!.CreateBasicProperties();
            properties.Persistent = true;
            properties.MessageId = eventData.EventId;
            properties.Timestamp = new AmqpTimestamp(DateTimeOffset.UtcNow.ToUnixTimeSeconds());
            properties.ContentType = "application/json";
            properties.Headers = new Dictionary<string, object>
            {
                ["x-event-type"] = eventData.EventType,
                ["x-source"] = eventData.Source,
                ["x-version"] = eventData.Version,
                ["x-correlation-id"] = eventData.CorrelationId ?? string.Empty
            };

            _rabbitChannel.BasicPublish(
                exchange: _exchangeName,
                routingKey: routingKey,
                basicProperties: properties,
                body: body);

            _logger.LogDebug("Published posting event {EventId} to RabbitMQ with routing key {RoutingKey}",
                eventData.EventId, routingKey);

            return true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to publish posting event {EventId} to RabbitMQ", eventData.EventId);
            _rabbitMqAvailable = false;
            return false;
        }
    }

    private async Task<bool> TryPublishToRedisAsync<T>(T eventData, string payload, CancellationToken ct) where T : PostingEventBase
    {
        try
        {
            if (_redisConnection == null || !_redisConnection.IsConnected)
            {
                InitializeRedis();
                if (!_redisAvailable) return false;
            }

            var subscriber = _redisConnection!.GetSubscriber();
            var channel = $"{_redisChannel}:{eventData.EventType.ToLowerInvariant().Replace(".", ":")}";

            var subscriberCount = await subscriber.PublishAsync(channel, payload);

            _logger.LogDebug("Published posting event {EventId} to Redis channel {Channel} ({Subscribers} subscribers)",
                eventData.EventId, channel, subscriberCount);

            var db = _redisConnection.GetDatabase();
            var streamKey = $"korenet:posting:stream:{DateTime.UtcNow:yyyyMMdd}";
            await db.StreamAddAsync(streamKey, new NameValueEntry[]
            {
                new("eventId", eventData.EventId),
                new("eventType", eventData.EventType),
                new("payload", payload),
                new("timestamp", DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString())
            });

            return true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to publish posting event {EventId} to Redis", eventData.EventId);
            _redisAvailable = false;
            return false;
        }
    }

    private async Task<bool> TryPublishToServiceBusAsync<T>(T eventData, string payload, CancellationToken ct) where T : PostingEventBase
    {
        try
        {
            if (_serviceBusSender == null)
            {
                InitializeServiceBus();
                if (!_serviceBusAvailable) return false;
            }

            var message = new ServiceBusMessage(payload)
            {
                MessageId = eventData.EventId,
                Subject = eventData.EventType,
                ContentType = "application/json",
                CorrelationId = eventData.CorrelationId ?? string.Empty,
                ApplicationProperties =
                {
                    ["EventType"] = eventData.EventType,
                    ["Source"] = eventData.Source,
                    ["Version"] = eventData.Version,
                    ["EmittedAtUtc"] = eventData.EmittedAtUtc.ToString("O")
                }
            };

            await _serviceBusSender!.SendMessageAsync(message, ct);

            _logger.LogDebug("Published posting event {EventId} to Azure Service Bus topic {Topic}",
                eventData.EventId, _serviceBusTopicName);

            return true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to publish posting event {EventId} to Azure Service Bus", eventData.EventId);
            _serviceBusAvailable = false;
            return false;
        }
    }

    private async Task LogSuccessfulPublish<T>(T eventData, string channel) where T : PostingEventBase
    {
        await _auditTrail.LogAsync("Posting.EventPublish.Success", new
        {
            eventData.EventId,
            eventData.EventType,
            channel,
            timestamp = DateTime.UtcNow
        });
    }

    public async Task<EventPublishResult> PublishPostingAppliedAsync(PostingAppliedEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public async Task<EventPublishResult> PublishPostingRejectedAsync(PostingRejectedEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public async Task<EventPublishResult> PublishReconciliationCompletedAsync(ReconciliationCompletedEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public async Task<EventPublishResult> PublishReconciliationFailedAsync(ReconciliationFailedEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public async Task<EventPublishResult> PublishAdmissibilityCheckedAsync(AdmissibilityCheckedEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public async Task<EventPublishResult> PublishBalanceSnapshotAsync(BalanceSnapshotEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public void Dispose()
    {
        _rabbitChannel?.Close();
        _rabbitChannel?.Dispose();
        _rabbitConnection?.Close();
        _rabbitConnection?.Dispose();
        _redisConnection?.Close();
        _redisConnection?.Dispose();
        _serviceBusSender?.DisposeAsync().AsTask().GetAwaiter().GetResult();
        _serviceBusClient?.DisposeAsync().AsTask().GetAwaiter().GetResult();
    }
}
