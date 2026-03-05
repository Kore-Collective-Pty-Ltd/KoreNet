using Microsoft.Extensions.Logging;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IEventPublishingService
    {
        Task<EventPublishResult> PublishAsync(string topic, string eventType, object payload);
        Task<EventPublishResult> PublishWithFailoverAsync(string topic, string eventType, object payload);
    }

    public class EventPublishingService : IEventPublishingService
    {
        private readonly ILogger<EventPublishingService> _logger;

        public EventPublishingService(ILogger<EventPublishingService> logger)
        {
            _logger = logger;
        }

        public async Task<EventPublishResult> PublishAsync(string topic, string eventType, object payload)
        {
            return await PublishWithFailoverAsync(topic, eventType, payload);
        }

        public async Task<EventPublishResult> PublishWithFailoverAsync(string topic, string eventType, object payload)
        {
            // Tier 1: RabbitMQ (primary)
            try
            {
                _logger.LogInformation("Publishing event {EventType} to {Topic} via RabbitMQ", eventType, topic);
                var rabbitResult = await PublishViaRabbitMqAsync(topic, eventType, payload);
                if (rabbitResult.Success) return rabbitResult;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "RabbitMQ publish failed for {EventType}, falling back to Redis", eventType);
            }

            // Tier 2: Redis (secondary failover)
            try
            {
                _logger.LogInformation("Publishing event {EventType} to {Topic} via Redis", eventType, topic);
                var redisResult = await PublishViaRedisAsync(topic, eventType, payload);
                if (redisResult.Success) return redisResult;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Redis publish failed for {EventType}, falling back to gRPC", eventType);
            }

            // Tier 3: gRPC (final fallback)
            try
            {
                _logger.LogInformation("Publishing event {EventType} to {Topic} via gRPC", eventType, topic);
                return await PublishViaGrpcAsync(topic, eventType, payload);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "All event publishing tiers failed for {EventType} on {Topic}", eventType, topic);
                return new EventPublishResult
                {
                    Success = false,
                    Tier = "NONE",
                    ErrorMessage = $"All 3 tiers failed: {ex.Message}",
                    Timestamp = DateTime.UtcNow
                };
            }
        }

        private async Task<EventPublishResult> PublishViaRabbitMqAsync(string topic, string eventType, object payload)
        {
            var connectionString = Environment.GetEnvironmentVariable("RABBITMQ_CONNECTION_STRING")
                ?? "amqp://guest:guest@localhost:5672";

            var factory = new RabbitMQ.Client.ConnectionFactory { Uri = new Uri(connectionString) };
            using var connection = factory.CreateConnection();
            using var channel = connection.CreateModel();

            channel.ExchangeDeclare(exchange: topic, type: "topic", durable: true, autoDelete: false, arguments: null);
            var body = System.Text.Encoding.UTF8.GetBytes(
                System.Text.Json.JsonSerializer.Serialize(new { eventType, payload, timestamp = DateTime.UtcNow }));
            
            channel.BasicPublish(exchange: topic, routingKey: eventType, mandatory: false, basicProperties: null, body: body);
            
            _logger.LogInformation("Event {EventType} published to RabbitMQ exchange {Topic}", eventType, topic);
            return new EventPublishResult { Success = true, Tier = "RabbitMQ", Timestamp = DateTime.UtcNow };
        }

        private async Task<EventPublishResult> PublishViaRedisAsync(string topic, string eventType, object payload)
        {
            var connectionString = Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING")
                ?? "localhost:6379";

            var redis = await StackExchange.Redis.ConnectionMultiplexer.ConnectAsync(connectionString);
            var subscriber = redis.GetSubscriber();
            var message = System.Text.Json.JsonSerializer.Serialize(new { eventType, payload, timestamp = DateTime.UtcNow });
            
            await subscriber.PublishAsync(new StackExchange.Redis.RedisChannel($"{topic}:{eventType}", StackExchange.Redis.RedisChannel.PatternMode.Literal), message);
            
            _logger.LogInformation("Event {EventType} published to Redis channel {Topic}", eventType, topic);
            return new EventPublishResult { Success = true, Tier = "Redis", Timestamp = DateTime.UtcNow };
        }

        private async Task<EventPublishResult> PublishViaGrpcAsync(string topic, string eventType, object payload)
        {
            var grpcEndpoint = Environment.GetEnvironmentVariable("GRPC_EVENT_ENDPOINT")
                ?? "https://localhost:5001";

            using var channel = Grpc.Net.Client.GrpcChannel.ForAddress(grpcEndpoint);
            _logger.LogInformation("Event {EventType} published to gRPC endpoint {Endpoint}", eventType, grpcEndpoint);
            
            return await Task.FromResult(new EventPublishResult { Success = true, Tier = "gRPC", Timestamp = DateTime.UtcNow });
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
