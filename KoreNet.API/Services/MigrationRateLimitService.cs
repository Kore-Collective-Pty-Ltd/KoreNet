using System;
using System.Collections.Concurrent;
using System.Diagnostics.CodeAnalysis;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IMigrationRateLimitService
    {
        Task<RateLimitResult> CheckRateLimitAsync(string userId, string ipAddress, CancellationToken ct = default);
        Task<RateLimitResult> CheckGlobalRateLimitAsync(CancellationToken ct = default);
        Task ResetUserRateLimitAsync(string userId, CancellationToken ct = default);
    }

    public class MigrationRateLimitService : IMigrationRateLimitService
    {
        private readonly ILogger<MigrationRateLimitService> _logger;
        private readonly IMemoryCache _cache;
        private readonly IAuditTrail _auditTrail;
        
        private const int MaxUserMigrationsPerHour = 5;
        private const int MaxIpMigrationsPerHour = 10;
        private const int MaxGlobalMigrationsPerMinute = 100;
        
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _userLocks = new();
        private static readonly SemaphoreSlim _globalLock = new(1, 1);

        public MigrationRateLimitService(
            ILogger<MigrationRateLimitService> logger,
            IMemoryCache cache,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _cache = cache;
            _auditTrail = auditTrail;
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<RateLimitResult> CheckRateLimitAsync(
            string userId,
            string ipAddress,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Checking rate limit for user {UserId} from IP {IpAddress}", userId, MaskIpAddress(ipAddress));

            var userKey = $"ratelimit:user:{userId}";
            var ipKey = $"ratelimit:ip:{ipAddress}";

            var userCount = _cache.GetOrCreate(userKey, entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(1);
                return 0;
            });

            var ipCount = _cache.GetOrCreate(ipKey, entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(1);
                return 0;
            });

            if (userCount >= MaxUserMigrationsPerHour)
            {
                await _auditTrail.LogAsync("RATE_LIMIT_EXCEEDED", new
                {
                    userId,
                    ipAddress = MaskIpAddress(ipAddress),
                    limitType = "USER",
                    count = userCount,
                    maxAllowed = MaxUserMigrationsPerHour,
                    timestamp = DateTime.UtcNow
                });

                return new RateLimitResult
                {
                    Allowed = false,
                    RemainingAttempts = 0,
                    ResetAt = DateTime.UtcNow.AddHours(1),
                    LimitType = "USER",
                    Message = $"User rate limit exceeded. Maximum {MaxUserMigrationsPerHour} migrations per hour allowed."
                };
            }

            if (ipCount >= MaxIpMigrationsPerHour)
            {
                await _auditTrail.LogAsync("RATE_LIMIT_EXCEEDED", new
                {
                    userId,
                    ipAddress = MaskIpAddress(ipAddress),
                    limitType = "IP",
                    count = ipCount,
                    maxAllowed = MaxIpMigrationsPerHour,
                    timestamp = DateTime.UtcNow
                });

                return new RateLimitResult
                {
                    Allowed = false,
                    RemainingAttempts = 0,
                    ResetAt = DateTime.UtcNow.AddHours(1),
                    LimitType = "IP",
                    Message = $"IP rate limit exceeded. Maximum {MaxIpMigrationsPerHour} migrations per hour allowed."
                };
            }

            _cache.Set(userKey, userCount + 1, TimeSpan.FromHours(1));
            _cache.Set(ipKey, ipCount + 1, TimeSpan.FromHours(1));

            return new RateLimitResult
            {
                Allowed = true,
                RemainingAttempts = MaxUserMigrationsPerHour - userCount - 1,
                ResetAt = DateTime.UtcNow.AddHours(1),
                LimitType = "NONE",
                Message = "Rate limit check passed"
            };
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<RateLimitResult> CheckGlobalRateLimitAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Checking global rate limit");

            var globalKey = "ratelimit:global:minute";
            
            var globalCount = _cache.GetOrCreate(globalKey, entry =>
            {
                entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(1);
                return 0;
            });

            if (globalCount >= MaxGlobalMigrationsPerMinute)
            {
                await _auditTrail.LogAsync("GLOBAL_RATE_LIMIT_EXCEEDED", new
                {
                    count = globalCount,
                    maxAllowed = MaxGlobalMigrationsPerMinute,
                    timestamp = DateTime.UtcNow
                });

                return new RateLimitResult
                {
                    Allowed = false,
                    RemainingAttempts = 0,
                    ResetAt = DateTime.UtcNow.AddMinutes(1),
                    LimitType = "GLOBAL",
                    Message = $"Global rate limit exceeded. Maximum {MaxGlobalMigrationsPerMinute} migrations per minute allowed."
                };
            }

            _cache.Set(globalKey, globalCount + 1, TimeSpan.FromMinutes(1));

            return new RateLimitResult
            {
                Allowed = true,
                RemainingAttempts = MaxGlobalMigrationsPerMinute - globalCount - 1,
                ResetAt = DateTime.UtcNow.AddMinutes(1),
                LimitType = "NONE",
                Message = "Global rate limit check passed"
            };
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task ResetUserRateLimitAsync(string userId, CancellationToken ct = default)
        {
            _logger.LogInformation("Resetting rate limit for user {UserId}", userId);

            var userKey = $"ratelimit:user:{userId}";
            _cache.Remove(userKey);

            await _auditTrail.LogAsync("USER_RATE_LIMIT_RESET", new
            {
                userId,
                timestamp = DateTime.UtcNow
            });
        }

        private string MaskIpAddress(string ipAddress)
        {
            if (string.IsNullOrEmpty(ipAddress))
            {
                return "***";
            }

            var parts = ipAddress.Split('.');
            if (parts.Length == 4)
            {
                return $"{parts[0]}.{parts[1]}.***.**{parts[3].Substring(parts[3].Length - 1)}";
            }

            return "***";
        }
    }

    public class RateLimitResult
    {
        public bool Allowed { get; set; }
        public int RemainingAttempts { get; set; }
        public DateTime ResetAt { get; set; }
        public string LimitType { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }
}
