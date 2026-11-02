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
        private readonly object _connLock = new();
        private IConnectionMultiplexer _redis;
        private DateTime _lastConnectAttempt = DateTime.MinValue;
        private readonly string _channel;
        private readonly string _connectionString;

        public RedisEventPublisher(IConfiguration config, ILogger<RedisEventPublisher> logger)
        {
            _logger = logger;
            _connectionString = config["Events:Redis:ConnectionString"] ?? string.Empty;
            _channel = config["Events:Redis:Channel"] ?? "korenet.events";
        }

        // Connection is established lazily and retried after failure — a single
        // transient connect failure must not permanently disable the publisher.
        private IConnectionMultiplexer GetConnection()
        {
            var existing = _redis;
            if (existing != null && existing.IsConnected) return existing;
            if ((DateTime.UtcNow - _lastConnectAttempt) < TimeSpan.FromSeconds(30))
                return existing;
            lock (_connLock)
            {
                if (_redis != null && _redis.IsConnected) return _redis;
                if ((DateTime.UtcNow - _lastConnectAttempt) < TimeSpan.FromSeconds(30))
                    return _redis;
                _lastConnectAttempt = DateTime.UtcNow;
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

                    _redis = ConnectionMultiplexer.Connect(options);
                    _logger.LogInformation("Redis connection established successfully");
                }
                catch (Exception ex)
                {
                    _redis = null;
                    _logger.LogError(ex, "Failed to connect to Redis. Event publishing will be disabled.");
                }
                return _redis;
            }
        }

        public async Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            try
            {
                var redis = GetConnection();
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

        public Task<bool> HealthAsync(CancellationToken ct = default)
        {
            try
            {
                var redis = GetConnection();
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
