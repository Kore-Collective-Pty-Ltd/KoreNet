namespace KoreNetMobileApp.Services.Api;

/// <summary>
/// Idempotency keys for mutating financial instructions. A key is generated per
/// logical operation and preserved across retries, screen restarts and process
/// death, so a double-tap or a reconnect can never duplicate a payment.
/// </summary>
public interface IIdempotencyKeyProvider
{
    /// <summary>Get the existing key for an operation scope, or create+keep one.</summary>
    Task<string> GetOrCreateKeyAsync(string operationScope, CancellationToken cancellationToken = default);

    /// <summary>Drop the key after the operation reaches a definitive state.</summary>
    Task ClearKeyAsync(string operationScope, CancellationToken cancellationToken = default);
}

/// <summary>
/// In-memory provider scoped to the app session; the durable implementation
/// persists via SecureStorage so keys survive app restarts (§59).
/// </summary>
public sealed class IdempotencyKeyProvider : IIdempotencyKeyProvider
{
    private readonly Func<string, CancellationToken, Task<string?>> _read;
    private readonly Func<string, string, CancellationToken, Task> _write;
    private readonly Func<string, CancellationToken, Task> _delete;
    private readonly System.Collections.Concurrent.ConcurrentDictionary<string, string> _cache = new();

    public IdempotencyKeyProvider(
        Func<string, CancellationToken, Task<string?>> read,
        Func<string, string, CancellationToken, Task> write,
        Func<string, CancellationToken, Task> delete)
    {
        _read = read;
        _write = write;
        _delete = delete;
    }

    /// <summary>In-memory only — for tests and non-durable callers.</summary>
    public static IdempotencyKeyProvider InMemory()
    {
        var store = new System.Collections.Concurrent.ConcurrentDictionary<string, string>();
        return new IdempotencyKeyProvider(
            (k, _) => Task.FromResult(store.TryGetValue(k, out var v) ? v : null),
            (k, v, _) => { store[k] = v; return Task.CompletedTask; },
            (k, _) => { store.TryRemove(k, out var removed); return Task.CompletedTask; });
    }

    public async Task<string> GetOrCreateKeyAsync(string operationScope, CancellationToken cancellationToken = default)
    {
        if (_cache.TryGetValue(operationScope, out var cached)) return cached;

        var stored = await _read(operationScope, cancellationToken);
        if (!string.IsNullOrEmpty(stored))
        {
            _cache[operationScope] = stored;
            return stored;
        }

        var key = $"idem-{Guid.NewGuid():N}";
        await _write(operationScope, key, cancellationToken);
        _cache[operationScope] = key;
        return key;
    }

    public async Task ClearKeyAsync(string operationScope, CancellationToken cancellationToken = default)
    {
        _cache.TryRemove(operationScope, out _);
        await _delete(operationScope, cancellationToken);
    }
}
