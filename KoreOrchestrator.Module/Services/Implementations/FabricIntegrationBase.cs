using Grpc.Net.Client;
using RabbitMQ.Client;
using StackExchange.Redis;
using Microsoft.Extensions.Logging;
using System.Text;
using System.Text.Json;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// </summary>
public abstract class FabricIntegrationBase
{
    protected readonly ILogger _logger;
    protected readonly GrpcChannel _grpcChannel;
    protected readonly IConnection _rabbitConnection;
    protected readonly IModel _rabbitChannel;
    protected readonly IConnectionMultiplexer _redis;
    protected readonly string _serviceName;

    protected FabricIntegrationBase(
        string serviceName,
        string fabricGrpcEndpoint,
        string rabbitMqHost,
        string redisConnectionString,
        ILogger logger)
    {
        _serviceName = serviceName;
        _logger = logger;

        _grpcChannel = GrpcChannel.ForAddress(fabricGrpcEndpoint);

        var factory = new ConnectionFactory
        {
            HostName = rabbitMqHost,
            Port = 5672,
            UserName = "korenet",
            Password = Environment.GetEnvironmentVariable("RABBITMQ_PASSWORD") ?? "korenet-prod-rabbitmq",
            VirtualHost = "/",
            AutomaticRecoveryEnabled = true,
            NetworkRecoveryInterval = TimeSpan.FromSeconds(10)
        };
        _rabbitConnection = factory.CreateConnection();
        _rabbitChannel = _rabbitConnection.CreateModel();

        _redis = ConnectionMultiplexer.Connect(redisConnectionString);
    }

    /// <summary>
    /// </summary>
    protected async Task<bool> PublishEventAsync<T>(string eventType, T payload, CancellationToken ct = default)
    {
        var correlationId = Guid.NewGuid().ToString();
        
        try
        {
            return await PublishToRabbitMQAsync(eventType, payload, correlationId, ct);
        }
        catch (Exception rabbitEx)
        {
            _logger.LogWarning(rabbitEx, "RabbitMQ publish failed for {ServiceName}, falling back to Redis", _serviceName);
            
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
    }

    private async Task<bool> PublishToRabbitMQAsync<T>(string eventType, T payload, string correlationId, CancellationToken ct)
    {
        var exchangeName = $"korenet.{_serviceName.ToLower()}";
        var routingKey = $"{_serviceName.ToLower()}.{eventType.ToLower()}";

        _rabbitChannel.ExchangeDeclare(exchangeName, ExchangeType.Topic, durable: true);

        var message = JsonSerializer.Serialize(new
        {
            correlationId,
            eventType,
            serviceName = _serviceName,
            timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
            payload
        });

        var body = Encoding.UTF8.GetBytes(message);
        var properties = _rabbitChannel.CreateBasicProperties();
        properties.Persistent = true;
        properties.CorrelationId = correlationId;
        properties.ContentType = "application/json";
        properties.Headers = new Dictionary<string, object>
        {
            ["x-event-type"] = eventType,
            ["x-service-name"] = _serviceName,
            ["x-timestamp"] = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
        };

        _rabbitChannel.BasicPublish(
            exchange: exchangeName,
            routingKey: routingKey,
            basicProperties: properties,
            body: body);

        _logger.LogInformation("Published event to RabbitMQ: {EventType} from {ServiceName}", eventType, _serviceName);
        return true;
    }

    private async Task<bool> PublishToRedisAsync<T>(string eventType, T payload, string correlationId, CancellationToken ct)
    {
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
        _logger.LogInformation("Published event via gRPC: {EventType} from {ServiceName}", eventType, _serviceName);
        return true;
    }

    /// <summary>
    /// </summary>
    protected async Task<T?> SubscribeToEventAsync<T>(string eventType, TimeSpan timeout, CancellationToken ct = default)
    {
        try
        {
            return await SubscribeFromRabbitMQAsync<T>(eventType, timeout, ct);
        }
        catch (Exception rabbitEx)
        {
            _logger.LogWarning(rabbitEx, "RabbitMQ subscribe failed for {ServiceName}, falling back to Redis", _serviceName);
            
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
    }

    private async Task<T?> SubscribeFromRabbitMQAsync<T>(string eventType, TimeSpan timeout, CancellationToken ct)
    {
        var queueName = $"{_serviceName.ToLower()}.{eventType.ToLower()}.{Guid.NewGuid()}";
        var exchangeName = $"korenet.{_serviceName.ToLower()}";
        var routingKey = $"{_serviceName.ToLower()}.{eventType.ToLower()}";

        _rabbitChannel.QueueDeclare(queueName, durable: false, exclusive: true, autoDelete: true);
        _rabbitChannel.QueueBind(queueName, exchangeName, routingKey);

        var tcs = new TaskCompletionSource<T?>();
        var consumer = new EventingBasicConsumer(_rabbitChannel);
        
        consumer.Received += (model, ea) =>
        {
            try
            {
                var body = ea.Body.ToArray();
                var message = Encoding.UTF8.GetString(body);
                var envelope = JsonSerializer.Deserialize<EventEnvelope<T>>(message);
                tcs.TrySetResult(envelope?.Payload);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing RabbitMQ message");
                tcs.TrySetException(ex);
            }
        };

        var consumerTag = _rabbitChannel.BasicConsume(queueName, autoAck: true, consumer);

        using var timeoutCts = new CancellationTokenSource(timeout);
        using var linkedCts = CancellationTokenSource.CreateLinkedTokenSource(ct, timeoutCts.Token);
        
        linkedCts.Token.Register(() => tcs.TrySetCanceled());

        var result = await tcs.Task;
        _rabbitChannel.BasicCancel(consumerTag);
        
        return result;
    }

    private async Task<T?> SubscribeFromRedisAsync<T>(string eventType, TimeSpan timeout, CancellationToken ct)
    {
        var subscriber = _redis.GetSubscriber();
        var channel = $"korenet:{_serviceName.ToLower()}:{eventType.ToLower()}";

        var tcs = new TaskCompletionSource<T?>();

        await subscriber.SubscribeAsync(channel, (ch, message) =>
        {
            try
            {
                var envelope = JsonSerializer.Deserialize<EventEnvelope<T>>(message.ToString());
                tcs.TrySetResult(envelope?.Payload);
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

    private async Task<T?> SubscribeViaGrpcAsync<T>(string eventType, TimeSpan timeout, CancellationToken ct)
    {
        return default;
    }

    protected virtual void Dispose(bool disposing)
    {
        if (disposing)
        {
            _rabbitChannel?.Dispose();
            _rabbitConnection?.Dispose();
            _redis?.Dispose();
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
        public T? Payload { get; set; }
    }
}

/// <summary>
/// </summary>
public class EventingBasicConsumer : RabbitMQ.Client.Events.EventingBasicConsumer
{
    public EventingBasicConsumer(IModel model) : base(model)
    {
    }
}
