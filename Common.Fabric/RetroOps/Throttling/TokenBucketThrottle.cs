using System;
using System.Collections.Concurrent;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Throttling
{
    public class TokenBucketThrottle : IChannelThrottle
    {
        private readonly ILogger<TokenBucketThrottle> _logger;
        private readonly ConcurrentDictionary<ConnectorType, TokenBucket> _buckets = new();
        private readonly ConcurrentDictionary<ConnectorType, SemaphoreSlim> _concurrencyLimits = new();
        private readonly ConcurrentDictionary<ConnectorType, ThrottleMetrics> _metrics = new();
        private ThrottleConfig _config;

        public TokenBucketThrottle(
            ILogger<TokenBucketThrottle> logger,
            ThrottleConfig? config = null)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            _config = config ?? new ThrottleConfig();

            InitializeBuckets();
        }

        private void InitializeBuckets()
        {
            foreach (ConnectorType connectorType in Enum.GetValues<ConnectorType>())
            {
                var (rps, maxConcurrency) = GetLimitsForConnector(connectorType);
                
                _buckets[connectorType] = new TokenBucket(rps, rps);
                _concurrencyLimits[connectorType] = new SemaphoreSlim(maxConcurrency, maxConcurrency);
                _metrics[connectorType] = new ThrottleMetrics();

                _logger.LogDebug(
                    "Initialized throttle for {ConnectorType}: RPS={Rps}, MaxConcurrency={MaxConcurrency}",
                    connectorType, rps, maxConcurrency);
            }
        }

        private (int rps, int maxConcurrency) GetLimitsForConnector(ConnectorType connectorType)
        {
            return connectorType switch
            {
                ConnectorType.KoreLedger => (_config.KoreLedgerRps, _config.KoreLedgerMaxConcurrency),
                ConnectorType.TreasuryMirror => (_config.TreasuryMirrorRps, _config.TreasuryMirrorMaxConcurrency),
                ConnectorType.BankFacingIndex => (_config.BankFacingIndexRps, _config.BankFacingIndexMaxConcurrency),
                _ => (10, 5)
            };
        }

        public async Task<bool> TryAcquireAsync(ConnectorType connectorType, CancellationToken cancellationToken = default)
        {
            var bucket = _buckets[connectorType];
            var semaphore = _concurrencyLimits[connectorType];
            var metrics = _metrics[connectorType];

            if (!bucket.TryConsume())
            {
                Interlocked.Increment(ref metrics.TotalThrottled);
                _logger.LogDebug("Request throttled for {ConnectorType} - rate limit exceeded", connectorType);
                return false;
            }

            var acquired = await semaphore.WaitAsync(0, cancellationToken);
            if (!acquired)
            {
                bucket.Return();
                Interlocked.Increment(ref metrics.TotalThrottled);
                _logger.LogDebug("Request throttled for {ConnectorType} - concurrency limit exceeded", connectorType);
                return false;
            }

            Interlocked.Increment(ref metrics.TotalProcessed);
            return true;
        }

        public Task ReleaseAsync(ConnectorType connectorType)
        {
            var semaphore = _concurrencyLimits[connectorType];
            semaphore.Release();
            return Task.CompletedTask;
        }

        public async Task<T> ExecuteWithThrottleAsync<T>(
            ConnectorType connectorType,
            Func<CancellationToken, Task<T>> operation,
            CancellationToken cancellationToken = default)
        {
            var bucket = _buckets[connectorType];
            var semaphore = _concurrencyLimits[connectorType];
            var metrics = _metrics[connectorType];

            while (!bucket.TryConsume())
            {
                Interlocked.Increment(ref metrics.TotalThrottled);
                await Task.Delay(bucket.RefillIntervalMs, cancellationToken);
            }

            await semaphore.WaitAsync(cancellationToken);
            try
            {
                Interlocked.Increment(ref metrics.TotalProcessed);
                return await operation(cancellationToken);
            }
            finally
            {
                semaphore.Release();
            }
        }

        public ThrottleStatus GetStatus(ConnectorType connectorType)
        {
            var bucket = _buckets[connectorType];
            var semaphore = _concurrencyLimits[connectorType];
            var metrics = _metrics[connectorType];
            var (rps, maxConcurrency) = GetLimitsForConnector(connectorType);

            return new ThrottleStatus
            {
                ConnectorType = connectorType,
                MaxRps = rps,
                MaxConcurrency = maxConcurrency,
                CurrentConcurrency = maxConcurrency - semaphore.CurrentCount,
                AvailableTokens = bucket.AvailableTokens,
                LastRefillAt = bucket.LastRefillAt,
                TotalRequestsProcessed = metrics.TotalProcessed,
                TotalRequestsThrottled = metrics.TotalThrottled
            };
        }

        public void UpdateConfig(ThrottleConfig config)
        {
            _config = config ?? throw new ArgumentNullException(nameof(config)); // Production: null guard
            
            foreach (ConnectorType connectorType in Enum.GetValues<ConnectorType>())
            {
                var (rps, maxConcurrency) = GetLimitsForConnector(connectorType);
                _buckets[connectorType].UpdateCapacity(rps);
            }

            _logger.LogInformation("Throttle configuration updated");
        }

        private class TokenBucket
        {
            private int _tokens;
            private readonly int _capacity;
            private DateTime _lastRefill;
            private readonly object _lock = new();

            public int RefillIntervalMs => 1000 / Math.Max(1, _capacity);
            public int AvailableTokens => _tokens;
            public DateTime LastRefillAt => _lastRefill;

            public TokenBucket(int capacity, int initialTokens)
            {
                _capacity = capacity;
                _tokens = initialTokens;
                _lastRefill = DateTime.UtcNow;
            }

            public bool TryConsume()
            {
                lock (_lock)
                {
                    Refill();
                    
                    if (_tokens > 0)
                    {
                        _tokens--;
                        return true;
                    }
                    
                    return false;
                }
            }

            public void Return()
            {
                lock (_lock)
                {
                    if (_tokens < _capacity)
                    {
                        _tokens++;
                    }
                }
            }

            public void UpdateCapacity(int newCapacity)
            {
                lock (_lock)
                {
                    if (_tokens > newCapacity)
                    {
                        _tokens = newCapacity;
                    }
                }
            }

            private void Refill()
            {
                var now = DateTime.UtcNow;
                var elapsed = (now - _lastRefill).TotalSeconds;
                var tokensToAdd = (int)(elapsed * _capacity);

                if (tokensToAdd > 0)
                {
                    _tokens = Math.Min(_capacity, _tokens + tokensToAdd);
                    _lastRefill = now;
                }
            }
        }

        private class ThrottleMetrics
        {
            public long TotalProcessed;
            public long TotalThrottled;
        }
    }
}
