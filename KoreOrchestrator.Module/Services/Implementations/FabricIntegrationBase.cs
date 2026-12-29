using System.Collections.Concurrent;
using Grpc.Net.Client;
using Azure.Messaging.ServiceBus;
using StackExchange.Redis;
using Microsoft.Extensions.Logging;
using System.Text;
using System.Text.Json;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// Base class for Fabric integration services using Azure Service Bus (primary), Redis (fallback), and gRPC (tertiary)
/// Migrated from RabbitMQ to Azure Service Bus for production reliability
/// </summary>
public abstract class FabricIntegrationBase
{
    protected readonly ILogger _logger;
    protected readonly GrpcChannel _grpcChannel;
    protected readonly ServiceBusClient? _serviceBusClient;
    protected readonly IConnectionMultiplexer _redis;
    protected readonly string _serviceName;
    protected readonly string _serviceBusNamespace;

    // Shared by every integration service in the process: one multiplexer per connection
    // string, otherwise ~30 services each open their own connections to Azure Redis.
    private static readonly ConcurrentDictionary<string, Lazy<IConnectionMultiplexer>> SharedRedis =
        new(StringComparer.Ordinal);

    private static IConnectionMultiplexer GetSharedRedis(string connectionString)
    {
        var shared = SharedRedis.GetOrAdd(connectionString, static cs => new Lazy<IConnectionMultiplexer>(() =>
        {
            var redisConfig = ConfigurationOptions.Parse(cs);
            redisConfig.AbortOnConnectFail = false;
            redisConfig.ConnectTimeout = 5000;
            redisConfig.SyncTimeout = 5000;
            return ConnectionMultiplexer.Connect(redisConfig);
        }));

        try
        {
            return shared.Value;
        }
        catch
        {
            SharedRedis.TryRemove(connectionString, out _);
            throw;
        }
    }

    protected FabricIntegrationBase(
        string serviceName,
        string fabricGrpcEndpoint,
        string serviceBusConnectionString,
        string redisConnectionString,
        ILogger logger)
    {
        _serviceName = serviceName;
        _logger = logger;
        _serviceBusNamespace = "korenet-sbus-alias.servicebus.windows.net";

        _grpcChannel = GrpcChannel.ForAddress(fabricGrpcEndpoint);

        // Initialize Azure Service Bus client
        if (!string.IsNullOrWhiteSpace(serviceBusConnectionString) && 
            !serviceBusConnectionString.StartsWith("amqp://"))
        {
            try
            {
                _serviceBusClient = new ServiceBusClient(serviceBusConnectionString);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to initialize Azure Service Bus client, will use Redis/gRPC fallback");
                _serviceBusClient = null;
            }
        }

        // Azure Cache for Redis — optional. When AzureRedis:ConnectionString (or legacy Redis:ConnectionString)
        // is not set, Redis is skipped entirely; Service Bus (primary) and gRPC (tertiary) remain active.
        if (!string.IsNullOrWhiteSpace(redisConnectionString))
        {
            try
            {
                _redis = GetSharedRedis(redisConnectionString);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Azure Cache for Redis unavailable for {ServiceName} — Service Bus and gRPC fallbacks will be used", serviceName);
                _redis = null!;
            }
        }
        else
        {
            _logger.LogInformation("Azure Cache for Redis not configured for {ServiceName} — Service Bus primary, gRPC fallback", serviceName);
            _redis = null!;
        }
    }

    /// <summary>
    /// Publish event with failover: Azure Service Bus -> Redis -> gRPC
    /// </summary>
    protected async Task<bool> PublishEventAsync<T>(string eventType, T payload, CancellationToken ct = default)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        
        // Try Azure Service Bus first
        if (_serviceBusClient != null)
        {
            try
            {
                return await PublishToServiceBusAsync(eventType, payload, correlationId, ct);
            }
            catch (Exception sbEx)
            {
                _logger.LogWarning(sbEx, "Azure Service Bus publish failed for {ServiceName}, falling back to Redis", _serviceName);
            }
        }
        
        // Fallback to Redis
        try
        {
            return await PublishToRedisAsync(eventType, payload, correlationId, ct);
        }
        catch (Exception redisEx)
        {
            _logger.LogWarning(redisEx, "Redis publish failed for {ServiceName}, falling back to gRPC", _serviceName);
            
            try
            {
                return await PublishViaGrpcAsync(eventType, payload, correlationId, ct);
            }
            catch (Exception grpcEx)
            {
                _logger.LogError(grpcEx, "All publish methods failed for {ServiceName}", _serviceName);
                return false;
            }
        }
    }

    private async Task<bool> PublishToServiceBusAsync<T>(string eventType, T payload, string correlationId, CancellationToken ct)
    {
        if (_serviceBusClient == null)
            throw new InvalidOperationException("Azure Service Bus client not initialized"); // Production: operation guard

        var topicName = $"korenet-{_serviceName.ToLower()}";
        
        await using var sender = _serviceBusClient.CreateSender(topicName);

        var envelope = new
        {
            correlationId,
            eventType,
            serviceName = _serviceName,
            timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
            payload
        };
        var message = JsonSerializer.Serialize(envelope);

        var serviceBusMessage = new ServiceBusMessage(Encoding.UTF8.GetBytes(message))
        {
            CorrelationId = correlationId,
            ContentType = "application/json",
            Subject = eventType,
            ApplicationProperties =
            {
                ["x-event-type"] = eventType,
                ["x-service-name"] = _serviceName,
                ["x-timestamp"] = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            }
        };

        global::Common.Fabric.Messaging.EventEnvelopeStamping.Apply(serviceBusMessage, envelope, "service:kore-orchestrator-module"); // PUB-05
        await sender.SendMessageAsync(serviceBusMessage, ct);

        _logger.LogInformation("Published event to Azure Service Bus: {EventType} from {ServiceName}", eventType, _serviceName);
        return true;
    }

    private async Task<bool> PublishToRedisAsync<T>(string eventType, T payload, string correlationId, CancellationToken ct)
    {
        if (_redis == null) throw new InvalidOperationException("Azure Cache for Redis not configured");
        var db = _redis.GetDatabase();
        var channel = $"korenet:{_serviceName.ToLower()}:{eventType.ToLower()}";

        var message = JsonSerializer.Serialize(new
        {
            correlationId,
            eventType,
            serviceName = _serviceName,
            timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
            payload
        });

        await db.PublishAsync(channel, message);

        _logger.LogInformation("Published event to Redis: {EventType} from {ServiceName}", eventType, _serviceName);
        return true;
    }

    private async Task<bool> PublishViaGrpcAsync<T>(string eventType, T payload, string correlationId, CancellationToken ct)
    {
        var message = JsonSerializer.Serialize(new
        {
            correlationId,
            eventType,
            serviceName = _serviceName,
            timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
            payload
        });

        var invoker = _grpcChannel.CreateCallInvoker();
        // Use unary call to Fabric gRPC event ingestion endpoint
        var method = new Grpc.Core.Method<byte[], byte[]>(
            Grpc.Core.MethodType.Unary,
            "korenet.fabric.EventIngestion",
            "PublishEvent",
            Grpc.Core.Marshallers.Create(b => b, b => b),
            Grpc.Core.Marshallers.Create(b => b, b => b));

        var requestBytes = Encoding.UTF8.GetBytes(message);
        await invoker.AsyncUnaryCall(method, null, new Grpc.Core.CallOptions(cancellationToken: ct), requestBytes);

        _logger.LogInformation("Published event via gRPC: {EventType} from {ServiceName} correlationId={CorrelationId}",
            eventType, _serviceName, correlationId);
        return true;
    }

    /// <summary>
    /// Subscribe to event with failover: Azure Service Bus -> Redis -> gRPC
    /// </summary>
    protected async Task<T> SubscribeToEventAsync<T>(string eventType, TimeSpan timeout, CancellationToken ct = default)
    {
        // Try Azure Service Bus first
        if (_serviceBusClient != null)
        {
            try
            {
                return await SubscribeFromServiceBusAsync<T>(eventType, timeout, ct);
            }
            catch (Exception sbEx)
            {
                _logger.LogWarning(sbEx, "Azure Service Bus subscribe failed for {ServiceName}, falling back to Redis", _serviceName);
            }
        }
        
        // Fallback to Redis
        try
        {
            return await SubscribeFromRedisAsync<T>(eventType, timeout, ct);
        }
        catch (Exception redisEx)
        {
            _logger.LogWarning(redisEx, "Redis subscribe failed for {ServiceName}, falling back to gRPC", _serviceName);
            
            try
            {
                return await SubscribeViaGrpcAsync<T>(eventType, timeout, ct);
            }
            catch (Exception grpcEx)
            {
                _logger.LogError(grpcEx, "All subscribe methods failed for {ServiceName}", _serviceName);
                return default;
            }
        }
    }

    private async Task<T> SubscribeFromServiceBusAsync<T>(string eventType, TimeSpan timeout, CancellationToken ct)
    {
        if (_serviceBusClient == null)
            throw new InvalidOperationException("Azure Service Bus client not initialized"); // Production: operation guard

        var topicName = $"korenet-{_serviceName.ToLower()}";
        var subscriptionName = $"{_serviceName.ToLower()}-{eventType.ToLower()}";

        await using var receiver = _serviceBusClient.CreateReceiver(topicName, subscriptionName);

        var message = await receiver.ReceiveMessageAsync(timeout, ct);
        
        if (message != null)
        {
            var body = message.Body.ToString();
            var envelope = JsonSerializer.Deserialize<EventEnvelope<T>>(body);
            await receiver.CompleteMessageAsync(message, ct);
            return envelope != null ? envelope.Payload : default!;
        }

        return default;
    }

    private async Task<T> SubscribeFromRedisAsync<T>(string eventType, TimeSpan timeout, CancellationToken ct)
    {
        if (_redis == null) throw new InvalidOperationException("Azure Cache for Redis not configured");
        var subscriber = _redis.GetSubscriber();
        var channel = $"korenet:{_serviceName.ToLower()}:{eventType.ToLower()}";

        var tcs = new TaskCompletionSource<T>();

        await subscriber.SubscribeAsync(channel, (ch, message) =>
        {
            try
            {
                var envelope = JsonSerializer.Deserialize<EventEnvelope<T>>(message.ToString());
                tcs.TrySetResult(envelope != null ? envelope.Payload : default!);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Redis message");
                tcs.TrySetException(ex);
            }
        });

        using var timeoutCts = new CancellationTokenSource(timeout);
        using var linkedCts = CancellationTokenSource.CreateLinkedTokenSource(ct, timeoutCts.Token);
        
        linkedCts.Token.Register(() => tcs.TrySetCanceled());

        var result = await tcs.Task;
        await subscriber.UnsubscribeAsync(channel);
        
        return result;
    }

    private async Task<T> SubscribeViaGrpcAsync<T>(string eventType, TimeSpan timeout, CancellationToken ct)
    {
        try
        {
            var invoker = _grpcChannel.CreateCallInvoker();
            var method = new Grpc.Core.Method<byte[], byte[]>(
                Grpc.Core.MethodType.Unary,
                "korenet.fabric.EventIngestion",
                "SubscribeEvent",
                Grpc.Core.Marshallers.Create(b => b, b => b),
                Grpc.Core.Marshallers.Create(b => b, b => b));

            var request = JsonSerializer.Serialize(new
            {
                eventType,
                serviceName = _serviceName,
                timeoutMs = (long)timeout.TotalMilliseconds
            });

            var requestBytes = Encoding.UTF8.GetBytes(request);
            var deadline = DateTime.UtcNow.Add(timeout);
            var responseBytes = await invoker.AsyncUnaryCall(method, null,
                new Grpc.Core.CallOptions(deadline: deadline, cancellationToken: ct), requestBytes);

            if (responseBytes != null && responseBytes.Length > 0)
            {
                var envelope = JsonSerializer.Deserialize<EventEnvelope<T>>(Encoding.UTF8.GetString(responseBytes));
                _logger.LogInformation("Received event via gRPC: {EventType} for {ServiceName}", eventType, _serviceName);
                return envelope != null ? envelope.Payload : default;
            }

            return default;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC subscribe failed for {EventType} from {ServiceName}", eventType, _serviceName);
            throw;
        }
    }

    protected virtual void Dispose(bool disposing)
    {
        if (disposing)
        {
            _serviceBusClient?.DisposeAsync().AsTask().Wait();
            _grpcChannel?.Dispose();
        }
    }

    public void Dispose()
    {
        Dispose(true);
        GC.SuppressFinalize(this);
    }

    private class EventEnvelope<T>
    {
        public string CorrelationId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public long Timestamp { get; set; }
        public T Payload { get; set; }
    }
}
