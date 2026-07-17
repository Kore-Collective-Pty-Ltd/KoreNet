namespace KoreNet.Companion.Core;

/// <summary>Offline-first last-known-good cache with an age stamp.</summary>
public sealed class OfflineCache<T> where T : class
{
    private readonly object _gate = new();
    private readonly Func<DateTimeOffset> _clock;
    private T? _value;
    private DateTimeOffset _storedAt;

    public OfflineCache(Func<DateTimeOffset>? clock = null) =>
        _clock = clock ?? (() => DateTimeOffset.UtcNow);

    public void Set(T value)
    {
        lock (_gate)
        {
            _value = value;
            _storedAt = _clock();
        }
    }

    /// <summary>Returns the cached value and its age, or (null, null) if empty.</summary>
    public (T? Value, TimeSpan? Age) Get()
    {
        lock (_gate)
        {
            if (_value is null)
            {
                return (null, null);
            }
            return (_value, _clock() - _storedAt);
        }
    }

    public bool HasValue
    {
        get
        {
            lock (_gate)
            {
                return _value is not null;
            }
        }
    }
}
