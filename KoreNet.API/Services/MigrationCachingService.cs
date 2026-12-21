using System;
using System.Diagnostics.CodeAnalysis;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IMigrationCachingService
    {
        Task<T?> GetCachedMigrationStateAsync<T>(string migrationId, CancellationToken ct = default) where T : class;
        Task SetCachedMigrationStateAsync<T>(string migrationId, T state, TimeSpan? expiration = null, CancellationToken ct = default) where T : class;
        Task InvalidateMigrationCacheAsync(string migrationId, CancellationToken ct = default);
        Task<bool> IsMigrationInProgressAsync(string migrationId, CancellationToken ct = default);
    }

    public class MigrationCachingService : IMigrationCachingService
    {
        private readonly ILogger<MigrationCachingService> _logger;
        private readonly IDistributedCache _cache;
        private readonly IAuditTrail _auditTrail;
        private static readonly TimeSpan DefaultExpiration = TimeSpan.FromHours(24);

        public MigrationCachingService(
            ILogger<MigrationCachingService> logger,
            IDistributedCache cache,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _cache = cache;
            _auditTrail = auditTrail;
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<T?> GetCachedMigrationStateAsync<T>(string migrationId, CancellationToken ct = default) where T : class
        {
            var cacheKey = GetCacheKey(migrationId, typeof(T).Name);
            _logger.LogInformation("Retrieving cached migration state for {MigrationId}, type {Type}", migrationId, typeof(T).Name);

            try
            {
                var cachedData = await _cache.GetStringAsync(cacheKey, ct);
                if (string.IsNullOrEmpty(cachedData))
                {
                    return null;
                }

                return JsonSerializer.Deserialize<T>(cachedData);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve cached state for migration {MigrationId}", migrationId);
                return null;
            }
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task SetCachedMigrationStateAsync<T>(
            string migrationId,
            T state,
            TimeSpan? expiration = null,
            CancellationToken ct = default) where T : class
        {
            var cacheKey = GetCacheKey(migrationId, typeof(T).Name);
            _logger.LogInformation("Caching migration state for {MigrationId}, type {Type}", migrationId, typeof(T).Name);

            try
            {
                var serializedData = JsonSerializer.Serialize(state);
                var options = new DistributedCacheEntryOptions
                {
                    AbsoluteExpirationRelativeToNow = expiration ?? DefaultExpiration
                };

                await _cache.SetStringAsync(cacheKey, serializedData, options, ct);

                await _auditTrail.LogAsync("MIGRATION_STATE_CACHED", new
                {
                    migrationId,
                    stateType = typeof(T).Name,
                    expirationMinutes = (expiration ?? DefaultExpiration).TotalMinutes,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cache state for migration {MigrationId}", migrationId);
            }
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task InvalidateMigrationCacheAsync(string migrationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Invalidating cache for migration {MigrationId}", migrationId);

            try
            {
                var cacheKeyPattern = $"migration:{migrationId}:*";
                
                await _cache.RemoveAsync(GetCacheKey(migrationId, "UserMigrationResult"), ct);
                await _cache.RemoveAsync(GetCacheKey(migrationId, "MigrationProgress"), ct);
                await _cache.RemoveAsync(GetCacheKey(migrationId, "FraudDetectionResult"), ct);
                await _cache.RemoveAsync(GetCacheKey(migrationId, "BiometricResult"), ct);

                await _auditTrail.LogAsync("MIGRATION_CACHE_INVALIDATED", new
                {
                    migrationId,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to invalidate cache for migration {MigrationId}", migrationId);
            }
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<bool> IsMigrationInProgressAsync(string migrationId, CancellationToken ct = default)
        {
            var cacheKey = $"migration:{migrationId}:in_progress";
            
            try
            {
                var value = await _cache.GetStringAsync(cacheKey, ct);
                return !string.IsNullOrEmpty(value) && value == "true";
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to check if migration {MigrationId} is in progress", migrationId);
                return false;
            }
        }

        private string GetCacheKey(string migrationId, string stateType)
        {
            return $"migration:{migrationId}:{stateType}";
        }
    }
}
