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
        private readonly IConnectionMultiplexer _redis;
        private readonly string _channel;

        public RedisEventPublisher(IConfiguration config, ILogger<RedisEventPublisher> logger)
        {
            _logger = logger;
            var cs = config["Events:Redis:ConnectionString"];
            _channel = config["Events:Redis:Channel"] ?? "korenet.events";
            _redis = ConnectionMultiplexer.Connect(cs);
        }

        public async Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            var db = _redis.GetSubscriber();
            var json = JsonSerializer.Serialize(payload);
            await db.PublishAsync($"{_channel}.{topic}", json);
        }

        public Task<bool> HealthAsync(CancellationToken ct = default)
        {
            try
            {
                var state = _redis.IsConnected;
                return Task.FromResult(state);
            }
            catch
            {
                return Task.FromResult(false);
            }
        }
    }
}
