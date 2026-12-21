using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Production Redis-based idempotency store for preventing duplicate transaction processing.
    /// Uses Azure Cache for Redis for distributed, persistent idempotency tracking.
    /// </summary>
    public sealed class RedisIdempotencyStore : IIdempotencyStore
    {
        private readonly ILogger<RedisIdempotencyStore>? _logger;
        private readonly IConnectionMultiplexer? _redis;
        private readonly IDatabase? _db;
        private readonly bool _isConfigured;

        // Azure Redis configuration
        private const string RedisHost = "korenet-redis.redis.cache.windows.net";
        private const int RedisPort = 6380;
        private const string KeyPrefix = "idempotency:";

        public RedisIdempotencyStore(ILogger<RedisIdempotencyStore>? logger = null, IConnectionMultiplexer? redis = null)
        {
            _logger = logger;

            try
            {
                if (redis != null)
                {
                    _redis = redis;
                    _db = _redis.GetDatabase();
                    _isConfigured = true;
                    _logger?.LogInformation("RedisIdempotencyStore initialized with injected connection");
                }
                else
                {
                    // Try to connect using environment variable or default Azure Redis
                    var connectionString = Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING");
                    
                    if (string.IsNullOrEmpty(connectionString))
                    {
                        var redisPassword = Environment.GetEnvironmentVariable("REDIS_PASSWORD") ?? "";
                        connectionString = $"{RedisHost}:{RedisPort},password={redisPassword},ssl=True,abortConnect=False";
                    }

                    var options = ConfigurationOptions.Parse(connectionString);
                    options.AbortOnConnectFail = false;
                    options.ConnectTimeout = 5000;
                    options.SyncTimeout = 5000;

                    _redis = ConnectionMultiplexer.Connect(options);
                    _db = _redis.GetDatabase();
                    _isConfigured = true;
                    _logger?.LogInformation("RedisIdempotencyStore initialized with Azure Redis at {Host}", RedisHost);
                }
            }
            catch (Exception ex)
            {
                _logger?.LogWarning(ex, "Failed to connect to Redis - idempotency store will be unavailable");
                _isConfigured = false;
            }
        }

        public async Task<bool> TryRegisterAsync(string scope, string key, int ttlSeconds)
        {
            if (!_isConfigured || _db == null)
            {
                _logger?.LogWarning("Redis is not configured - idempotency check skipped for {Scope}:{Key}", scope, key);
                return true; // Allow operation if Redis is unavailable
            }

            try
            {
                var redisKey = $"{KeyPrefix}{scope}:{key}";
                var ttl = TimeSpan.FromSeconds(Math.Max(1, ttlSeconds));

                // Use SET with NX (only set if not exists) and EX (expiry)
                var wasSet = await _db.StringSetAsync(redisKey, DateTime.UtcNow.ToString("O"), ttl, When.NotExists);

                if (wasSet)
                {
                    _logger?.LogDebug("Registered idempotency key {Key} with TTL {TTL}s", redisKey, ttlSeconds);
                }
                else
                {
                    _logger?.LogInformation("Idempotency key {Key} already exists - duplicate request blocked", redisKey);
                }

                return wasSet;
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Failed to register idempotency key {Scope}:{Key}", scope, key);
                return true; // Allow operation on error to prevent blocking legitimate requests
            }
        }

        public async Task<bool> ExistsAsync(string scope, string key)
        {
            if (!_isConfigured || _db == null)
            {
                _logger?.LogWarning("Redis is not configured - idempotency check skipped for {Scope}:{Key}", scope, key);
                return false;
            }

            try
            {
                var redisKey = $"{KeyPrefix}{scope}:{key}";
                var exists = await _db.KeyExistsAsync(redisKey);
                return exists;
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Failed to check idempotency key {Scope}:{Key}", scope, key);
                return false;
            }
        }
    }
}
