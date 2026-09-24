using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace SATOSHI.Settlement.Core.Services;

/// <summary>
/// Redis-backed writer lock for multi-replica SATOSHI deployments.
/// Uses SET NX with token ownership and Lua-guarded release.
/// </summary>
public sealed class RedisSatoshiSettlementLock : ISatoshiSettlementLock
{
    private const string LockKey = "satoshi:settlement:writer";
    private static readonly TimeSpan LockTtl = TimeSpan.FromSeconds(60);
    private static readonly TimeSpan RetryDelay = TimeSpan.FromMilliseconds(50);

    private readonly IDatabase _redis;
    private readonly ILogger<RedisSatoshiSettlementLock> _logger;

    public RedisSatoshiSettlementLock(IConnectionMultiplexer multiplexer, ILogger<RedisSatoshiSettlementLock> logger)
    {
        ArgumentNullException.ThrowIfNull(multiplexer);
        _redis = multiplexer.GetDatabase();
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task<IAsyncDisposable> AcquireAsync(CancellationToken cancellationToken = default)
    {
        var token = Guid.NewGuid().ToString("N");
        while (!cancellationToken.IsCancellationRequested)
        {
            if (await _redis.StringSetAsync(LockKey, token, LockTtl, When.NotExists))
            {
                _logger.LogDebug("SATOSHI settlement writer lock acquired.");
                return new Releaser(_redis, LockKey, token, _logger);
            }

            await Task.Delay(RetryDelay, cancellationToken);
        }

        cancellationToken.ThrowIfCancellationRequested();
        throw new OperationCanceledException(cancellationToken);
    }

    private sealed class Releaser : IAsyncDisposable
    {
        private readonly IDatabase _redis;
        private readonly string _key;
        private readonly string _token;
        private readonly ILogger _logger;
        private int _released;

        private const string ReleaseScript = """
            if redis.call('get', KEYS[1]) == ARGV[1] then
              return redis.call('del', KEYS[1])
            else
              return 0
            end
            """;

        public Releaser(IDatabase redis, string key, string token, ILogger logger)
        {
            _redis = redis;
            _key = key;
            _token = token;
            _logger = logger;
        }

        public async ValueTask DisposeAsync()
        {
            if (Interlocked.Exchange(ref _released, 1) != 0)
                return;

            try
            {
                await _redis.ScriptEvaluateAsync(ReleaseScript, [_key], [_token]);
                _logger.LogDebug("SATOSHI settlement writer lock released.");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to release SATOSHI settlement writer lock.");
            }
        }
    }
}
