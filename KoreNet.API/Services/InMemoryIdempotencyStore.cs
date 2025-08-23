using System;
using System.Collections.Concurrent;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public sealed class InMemoryIdempotencyStore : IIdempotencyStore
    {
        private readonly ConcurrentDictionary<string, DateTime> _entries = new();

        public Task<bool> TryRegisterAsync(string scope, string key, int ttlSeconds)
        {
            var k = $"{scope}:{key}";
            var now = DateTime.UtcNow;
            Cleanup(now);
            var added = _entries.TryAdd(k, now.AddSeconds(Math.Max(1, ttlSeconds)));
            return Task.FromResult(added);
        }

        public Task<bool> ExistsAsync(string scope, string key)
        {
            var k = $"{scope}:{key}";
            if (_entries.TryGetValue(k, out var exp))
            {
                if (DateTime.UtcNow <= exp) return Task.FromResult(true);
                _entries.TryRemove(k, out _);
            }
            return Task.FromResult(false);
        }

        private void Cleanup(DateTime now)
        {
            foreach (var kv in _entries)
            {
                if (now > kv.Value)
                {
                    _entries.TryRemove(kv.Key, out _);
                }
            }
        }
    }
}
