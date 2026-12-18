using System.Collections.Concurrent;

namespace KoreNet.Platform.Governance;

/// <summary>
/// Simple thread-safe fixed-window rate limiter used by the governance engine to enforce
/// per-principal / per-tool execution rate limits.
/// </summary>
public sealed class RateLimiter
{
    private sealed class Window
    {
        public long WindowStartTicks;
        public int Count;
    }

    private readonly ConcurrentDictionary<string, Window> _windows = new();
    private readonly TimeProvider _time;

    public RateLimiter(TimeProvider? timeProvider = null) => _time = timeProvider ?? TimeProvider.System;

    /// <summary>
    /// Attempts to consume one unit against <paramref name="key"/>. Returns <c>true</c> when
    /// within the allowed <paramref name="limit"/> for the rolling <paramref name="window"/>.
    /// A non-positive limit means "no limit".
    /// </summary>
    public bool TryAcquire(string key, int limit, TimeSpan window)
    {
        if (limit <= 0) return true;

        var now = _time.GetUtcNow().UtcTicks;
        var w = _windows.GetOrAdd(key, _ => new Window { WindowStartTicks = now, Count = 0 });

        lock (w)
        {
            if (now - w.WindowStartTicks >= window.Ticks)
            {
                w.WindowStartTicks = now;
                w.Count = 0;
            }

            if (w.Count >= limit) return false;
            w.Count++;
            return true;
        }
    }
}
