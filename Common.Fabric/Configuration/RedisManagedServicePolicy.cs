using System;

namespace Common.Fabric.Configuration
{
    /// <summary>
    /// Enforces Azure Cache for Redis (managed) only — no in-cluster Redis or in-memory cache fallback.
    /// </summary>
    public static class RedisManagedServicePolicy
    {
        public const string ManagedHostSuffix = ".redis.cache.windows.net";
        public const string DefaultManagedHost = "korenet-redis.redis.cache.windows.net";
        public const int DefaultManagedSslPort = 6380;

        private static readonly string[] ForbiddenFragments =
        {
            "redis-service",
            "redis-master",
            "redis-headless",
            "redis://redis",
            ".svc.cluster.local:6379",
            "localhost:6379",
            "127.0.0.1:6379",
            "redis:6379",
            "benjii-redis",
            "livinci-redis"
        };

        public static bool IsManagedServiceEndpoint(string? connectionString)
        {
            if (string.IsNullOrWhiteSpace(connectionString))
                return false;

            var normalized = connectionString.Trim();
            if (normalized.Contains(ManagedHostSuffix, StringComparison.OrdinalIgnoreCase))
                return true;

            foreach (var fragment in ForbiddenFragments)
            {
                if (normalized.Contains(fragment, StringComparison.OrdinalIgnoreCase))
                    return false;
            }

            // Non-Azure host on plain 6379 is treated as in-cluster / forbidden
            if (normalized.Contains(":6379", StringComparison.OrdinalIgnoreCase)
                && !normalized.Contains(ManagedHostSuffix, StringComparison.OrdinalIgnoreCase))
            {
                return false;
            }

            return false;
        }

        public static string? ValidateOrNull(string? connectionString)
        {
            if (string.IsNullOrWhiteSpace(connectionString))
                return null;

            return IsManagedServiceEndpoint(connectionString)
                ? connectionString
                : null;
        }
    }
}
