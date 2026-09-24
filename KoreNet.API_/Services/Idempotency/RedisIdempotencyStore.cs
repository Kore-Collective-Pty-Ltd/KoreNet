using System;
using System.Text.Json;
using System.Threading.Tasks;
using KoreNet.API.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.API.Services.Idempotency
{
    public class RedisIdempotencyStore : ISettlementIdempotencyStore
    {
        private readonly IConnectionMultiplexer? _redis;
        private readonly string _keyPrefix;

        private readonly ILogger<RedisIdempotencyStore> _logger;

        public RedisIdempotencyStore(IConfiguration config, ILogger<RedisIdempotencyStore> logger)
        {
            _logger = logger;
            _keyPrefix = config["Idempotency:KeyPrefix"] ?? "idemp";
            try
            {
                var cs = config["Idempotency:Redis:ConnectionString"]
                    ?? throw new InvalidOperationException(
                        "[IDEMPOTENCY_STORE_MISCONFIGURED] Idempotency:Redis:ConnectionString is not set. " +
                        "Configure a valid Redis connection string to enable idempotency protection. " +
                        "Without it, duplicate settlement requests are NOT guarded.");
                _redis = ConnectionMultiplexer.Connect(cs);
            }
            catch (InvalidOperationException)
            {
                _logger.LogError(
                    "[IDEMPOTENCY_STORE_UNAVAILABLE] Redis connection string not configured. " +
                    "Idempotency store is DISABLED — duplicate submissions will NOT be rejected.");
                _redis = null!;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "[IDEMPOTENCY_STORE_UNAVAILABLE] Redis connection failed. " +
                    "Idempotency store is DISABLED — duplicate submissions will NOT be rejected.");
                _redis = null!;
            }
        }

        public async Task<(bool exists, OrchestrationResult? result)> TryGetAsync(string scope, string key)
        {
            if (_redis == null)
            {
                _logger.LogWarning(
                    "[IDEMPOTENCY_BYPASS] Idempotency store unavailable — skipping duplicate check for scope={Scope} key={Key}",
                    scope, key);
                return (false, null);
            }
            
            var db = _redis.GetDatabase();
            var val = await db.StringGetAsync(BuildKey(scope, key));
            if (val.IsNullOrEmpty) return (false, null);
            var obj = JsonSerializer.Deserialize<OrchestrationResult>((string)val!);
            return (obj != null, obj);
        }

        public async Task SetAsync(string scope, string key, OrchestrationResult result, TimeSpan ttl)
        {
            if (_redis == null)
            {
                _logger.LogWarning(
                    "[IDEMPOTENCY_BYPASS] Idempotency store unavailable — cannot persist result for scope={Scope} key={Key}",
                    scope, key);
                return;
            }
            
            var db = _redis.GetDatabase();
            var json = JsonSerializer.Serialize(result);
            await db.StringSetAsync(BuildKey(scope, key), json, ttl);
        }

        private string BuildKey(string scope, string key) => $"{_keyPrefix}:{scope}:{key}";
    }
}
