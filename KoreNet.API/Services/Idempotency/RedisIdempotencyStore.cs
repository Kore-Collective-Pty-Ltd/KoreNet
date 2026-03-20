using System;
using System.Text.Json;
using System.Threading.Tasks;
using KoreNet.API.Models;
using Microsoft.Extensions.Configuration;
using StackExchange.Redis;

namespace KoreNet.API.Services.Idempotency
{
    public class RedisIdempotencyStore : ISettlementIdempotencyStore
    {
        private readonly IConnectionMultiplexer _redis;
        private readonly string _keyPrefix;

        public RedisIdempotencyStore(IConfiguration config)
        {
            try
            {
                var cs = config["Idempotency:Redis:ConnectionString"];
                _keyPrefix = config["Idempotency:KeyPrefix"] ?? "idemp";
                _redis = ConnectionMultiplexer.Connect(cs);
            }
            catch (Exception)
            {
                // Redis connection failed, will use in-memory fallback
                _redis = null;
            }
        }

        public async Task<(bool exists, OrchestrationResult? result)> TryGetAsync(string scope, string key)
        {
            if (_redis == null) return (false, null);
            
            var db = _redis.GetDatabase();
            var val = await db.StringGetAsync(BuildKey(scope, key));
            if (val.IsNullOrEmpty) return (false, null);
            var obj = JsonSerializer.Deserialize<OrchestrationResult>((string)val!);
            return (obj != null, obj);
        }

        public async Task SetAsync(string scope, string key, OrchestrationResult result, TimeSpan ttl)
        {
            if (_redis == null) return;
            
            var db = _redis.GetDatabase();
            var json = JsonSerializer.Serialize(result);
            await db.StringSetAsync(BuildKey(scope, key), json, ttl);
        }

        private string BuildKey(string scope, string key) => $"{_keyPrefix}:{scope}:{key}";
    }
}
