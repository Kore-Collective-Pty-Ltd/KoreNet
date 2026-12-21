using StackExchange.Redis;

namespace KoreNation.Module.Services;

/// <summary>Mutual exclusion for registry read-modify-write cycles across replicas.</summary>
public interface IRegistryLock
{
    /// <summary>
    /// Acquires the lock for <paramref name="resource"/>. Throws
    /// <see cref="TimeoutException"/> when it cannot be acquired in time, so a
    /// caller never mutates a registry without holding the lock.
    /// </summary>
    Task<IAsyncDisposable> AcquireAsync(string resource, CancellationToken ct = default);
}

/// <summary>
/// Redis lock (<c>SET key token NX PX ttl</c>) released by a compare-and-delete
/// script so a holder can only release its own lease.
/// </summary>
public sealed class RedisRegistryLock : IRegistryLock
{
    private const string ReleaseScript =
        "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end";

    private readonly IConnectionMultiplexer _redis;
    private readonly ILogger<RedisRegistryLock> _logger;
    private readonly TimeSpan _lease;
    private readonly TimeSpan _acquireTimeout;

    public RedisRegistryLock(IConnectionMultiplexer redis, ILogger<RedisRegistryLock> logger, IConfiguration configuration)
    {
        _redis = redis;
        _logger = logger;
        _lease = TimeSpan.FromSeconds(ReadPositive(configuration, "KoreNation:RegistryLock:LeaseSeconds", 30));
        _acquireTimeout = TimeSpan.FromSeconds(ReadPositive(configuration, "KoreNation:RegistryLock:AcquireTimeoutSeconds", 10));
    }

    public async Task<IAsyncDisposable> AcquireAsync(string resource, CancellationToken ct = default)
    {
        var key = new RedisKey($"korenation:lock:{resource}");
        var token = Guid.NewGuid().ToString("N");
        var db = _redis.GetDatabase();
        var deadline = DateTime.UtcNow + _acquireTimeout;
        var delay = TimeSpan.FromMilliseconds(20);

        while (true)
        {
            ct.ThrowIfCancellationRequested();
            if (await db.StringSetAsync(key, token, _lease, When.NotExists))
                return new Lease(db, key, token, _logger);

            if (DateTime.UtcNow >= deadline)
            {
                _logger.LogError("Registry lock {Resource} not acquired within {Timeout}", resource, _acquireTimeout);
                throw new TimeoutException($"Registry lock '{resource}' could not be acquired within {_acquireTimeout.TotalSeconds:0}s");
            }

            await Task.Delay(delay, ct);
            delay = TimeSpan.FromMilliseconds(Math.Min(delay.TotalMilliseconds * 2, 250));
        }
    }

    private static int ReadPositive(IConfiguration configuration, string key, int fallback)
        => int.TryParse(configuration[key], out var v) && v > 0 ? v : fallback;

    private sealed class Lease(IDatabase db, RedisKey key, string token, ILogger logger) : IAsyncDisposable
    {
        public async ValueTask DisposeAsync()
        {
            try
            {
                await db.ScriptEvaluateAsync(ReleaseScript, new[] { key }, new RedisValue[] { token });
            }
            catch (Exception ex)
            {
                // The lease TTL bounds how long an unreleased lock can block other writers.
                logger.LogError(ex, "Failed to release registry lock {Key}; it will expire with its lease", key.ToString());
            }
        }
    }
}
