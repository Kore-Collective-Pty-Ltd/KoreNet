using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace Common.Fabric.RetroOps.Idempotency
{
    public class RedisIdempotencyStore : IIdempotencyStore
    {
        private readonly IConnectionMultiplexer _redis;
        private readonly ILogger<RedisIdempotencyStore> _logger;
        private readonly string _keyPrefix;
        private const string LockSuffix = ":lock";
        private const string RecordSuffix = ":record";

        public RedisIdempotencyStore(
            IConnectionMultiplexer redis,
            ILogger<RedisIdempotencyStore> logger,
            string keyPrefix = "retro-ops:idemp")
        {
            _redis = redis ?? throw new ArgumentNullException(nameof(redis));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
            _keyPrefix = keyPrefix;
        }

        public async Task<bool> AcquireLockAsync(string key, TimeSpan ttl, CancellationToken cancellationToken = default)
        {
            try
            {
                var db = _redis.GetDatabase();
                var lockKey = $"{_keyPrefix}:{key}{LockSuffix}";
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var acquired = await db.StringSetAsync(
                    lockKey,
                    lockValue,
                    ttl,
                    When.NotExists,
                    CommandFlags.None);

                if (acquired)
                {
                    _logger.LogDebug("Acquired idempotency lock for key {Key} with TTL {Ttl}", key, ttl);
                }
                else
                {
                    _logger.LogDebug("Failed to acquire idempotency lock for key {Key} - already held", key);
                }

                return acquired;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error acquiring idempotency lock for key {Key}", key);
                throw;
            }
        }

        public async Task ReleaseLockAsync(string key, CancellationToken cancellationToken = default)
        {
            try
            {
                var db = _redis.GetDatabase();
                var lockKey = $"{_keyPrefix}:{key}{LockSuffix}";

                await db.KeyDeleteAsync(lockKey);
                _logger.LogDebug("Released idempotency lock for key {Key}", key);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error releasing idempotency lock for key {Key}", key);
                throw;
            }
        }

        public async Task MarkCompleteAsync(string key, string completionHash, DateTime completedAt, string runId, CancellationToken cancellationToken = default)
        {
            try
            {
                var db = _redis.GetDatabase();
                var recordKey = $"{_keyPrefix}:{key}{RecordSuffix}";

                var record = new IdempotencyRecord
                {
                    Key = key,
                    CompletionHash = completionHash,
                    CompletedAt = completedAt.ToUniversalTime(),
                    RunId = runId,
                    IsComplete = true
                };

                var json = JsonSerializer.Serialize(record);
                await db.StringSetAsync(recordKey, json);

                _logger.LogInformation("Marked idempotency key {Key} as complete with hash {Hash}", key, completionHash);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error marking idempotency key {Key} as complete", key);
                throw;
            }
        }

        public async Task<IdempotencyRecord?> GetRecordAsync(string key, CancellationToken cancellationToken = default)
        {
            try
            {
                var db = _redis.GetDatabase();
                var recordKey = $"{_keyPrefix}:{key}{RecordSuffix}";

                var json = await db.StringGetAsync(recordKey);
                if (json.IsNullOrEmpty)
                {
                    return null;
                }

                return JsonSerializer.Deserialize<IdempotencyRecord>(json!);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting idempotency record for key {Key}", key);
                throw;
            }
        }

        public async Task<bool> IsCompleteAsync(string key, CancellationToken cancellationToken = default)
        {
            var record = await GetRecordAsync(key, cancellationToken);
            return record?.IsComplete ?? false;
        }

        public string GenerateIdempotencyKey(string txId, string uetr, DateTime originalReleaseTs, decimal amount, string currency)
        {
            return IdempotencyKeyGenerator.Generate(txId, uetr, originalReleaseTs, amount, currency);
        }
    }
}
