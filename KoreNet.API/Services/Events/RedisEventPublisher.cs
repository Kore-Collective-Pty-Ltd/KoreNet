using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.API.Messaging
{
    public class RedisEventPublisher : IEventPublisher
    {
        private readonly ILogger<RedisEventPublisher> _logger;
        private readonly Lazy<IConnectionMultiplexer> _redis;
        private readonly string _channel;
        private readonly string _connectionString;

        public RedisEventPublisher(IConfiguration config, ILogger<RedisEventPublisher> logger)
        {
            _logger = logger;
            _connectionString = config["Events:Redis:ConnectionString"] ?? string.Empty;
            _channel = config["Events:Redis:Channel"] ?? "korenet.events";
            
            _redis = new Lazy<IConnectionMultiplexer>(() =>
            {
                try
                {
                    if (string.IsNullOrEmpty(_connectionString))
                    {
                        _logger.LogWarning("Redis connection string is not configured. Event publishing will be disabled.");
                        return null;
                    }

                    var options = ConfigurationOptions.Parse(_connectionString);
                    options.AbortOnConnectFail = false;
                    options.ConnectRetry = 5;
                    options.ConnectTimeout = 10000;
                    options.SyncTimeout = 10000;
                    
                    var multiplexer = ConnectionMultiplexer.Connect(options);
                    _logger.LogInformation("Redis connection established successfully");
                    return multiplexer;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to connect to Redis. Event publishing will be disabled.");
                    return null;
                }
            });
        }

        public async Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            try
            {
                var redis = _redis.Value;
                if (redis == null || !redis.IsConnected)
                {
                    _logger.LogWarning("Redis is not connected. Skipping event publish for topic: {Topic}", topic);
                    return;
                }

                var db = redis.GetSubscriber();
                var json = JsonSerializer.Serialize(payload);
                await db.PublishAsync($"{_channel}.{topic}", json);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish event to Redis topic: {Topic}", topic);
            }
        }

        public Task PublishAsync(
            string topic,
            object payload,
            IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default)
        {
            // Redis pub/sub has no broker-side message properties; the payload is published unchanged.
            ArgumentNullException.ThrowIfNull(applicationProperties);
            return PublishAsync(topic, payload, ct);
        }

        public Task<bool> HealthAsync(CancellationToken ct = default)
        {
            try
            {
                var redis = _redis.Value;
                var state = redis?.IsConnected ?? false;
                return Task.FromResult(state); // Production: sync result wrapped
            }
            catch
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }
        }
    }
}
