using System.Collections.Concurrent;
using System.Text.Json;
using Microsoft.Extensions.Caching.Distributed;

namespace KoreNation.Module.Services;

/// <summary>
/// Redis-backed persistence for the KoreNation registries (passports, citizens,
/// jurisdictions, sovereign entities, proposals, governance actions, omega
/// operations). Each registry is stored as a single JSON document. Mutations
/// go through <see cref="UpdateAsync{T, TResult}"/>, which holds a distributed
/// per-registry lock for the whole read-modify-write so concurrent requests on
/// different replicas cannot overwrite each other's changes.
/// Entries never expire: these are nation-registry records, not cache data.
/// </summary>
public sealed class RegistryStore
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web) { IncludeFields = true };

    private readonly IDistributedCache _cache;
    private readonly IRegistryLock _lock;

    public RegistryStore(IDistributedCache cache, IRegistryLock registryLock)
    {
        _cache = cache;
        _lock = registryLock;
    }

    public async Task<ConcurrentDictionary<string, T>> LoadAsync<T>(string registry, CancellationToken ct = default) where T : class
    {
        var raw = await _cache.GetStringAsync(Key(registry), ct);
        if (string.IsNullOrEmpty(raw))
            return new ConcurrentDictionary<string, T>(StringComparer.OrdinalIgnoreCase);
        var items = JsonSerializer.Deserialize<Dictionary<string, T>>(raw, JsonOptions) ?? new();
        return new ConcurrentDictionary<string, T>(items, StringComparer.OrdinalIgnoreCase);
    }

    /// <summary>
    /// Loads <paramref name="registry"/>, applies <paramref name="mutate"/> and
    /// persists the result when the mutation asks for it, all under the
    /// registry's distributed lock. Throws if the lock cannot be acquired.
    /// </summary>
    public async Task<TResult> UpdateAsync<T, TResult>(
        string registry,
        Func<ConcurrentDictionary<string, T>, RegistryMutation<TResult>> mutate,
        CancellationToken ct = default) where T : class
    {
        await using var handle = await _lock.AcquireAsync(Key(registry), ct);
        var data = await LoadAsync<T>(registry, ct);
        var mutation = mutate(data);
        if (mutation.Persist)
            await SaveUnlockedAsync(registry, data, ct);
        return mutation.Result;
    }

    private async Task SaveUnlockedAsync<T>(string registry, ConcurrentDictionary<string, T> data, CancellationToken ct) where T : class
    {
        await _cache.SetStringAsync(Key(registry), JsonSerializer.Serialize(data, JsonOptions), ct);
    }

    private static string Key(string registry) => $"registry:{registry}";
}

/// <summary>Outcome of a registry mutation: the value to return and whether to persist.</summary>
public readonly record struct RegistryMutation<TResult>(TResult Result, bool Persist)
{
    public static RegistryMutation<TResult> Save(TResult result) => new(result, true);
    public static RegistryMutation<TResult> NoChange(TResult result) => new(result, false);
}
