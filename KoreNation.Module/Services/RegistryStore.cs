using System.Collections.Concurrent;
using System.Text.Json;
using Microsoft.Extensions.Caching.Distributed;

namespace KoreNation.Module.Services;

/// <summary>
/// Redis-backed persistence for the KoreNation registries (passports, citizens,
/// jurisdictions, sovereign entities, proposals, governance actions, omega
/// operations). Each registry is stored as a single JSON document, following
/// the same read-modify-write pattern as KoreNationGovernanceService in the API.
/// Entries never expire: these are nation-registry records, not cache data.
/// </summary>
public sealed class RegistryStore
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web) { IncludeFields = true };

    private readonly IDistributedCache _cache;

    public RegistryStore(IDistributedCache cache)
    {
        _cache = cache;
    }

    public async Task<ConcurrentDictionary<string, T>> LoadAsync<T>(string registry, CancellationToken ct = default) where T : class
    {
        var raw = await _cache.GetStringAsync(Key(registry), ct);
        if (string.IsNullOrEmpty(raw))
            return new ConcurrentDictionary<string, T>(StringComparer.OrdinalIgnoreCase);
        var items = JsonSerializer.Deserialize<Dictionary<string, T>>(raw, JsonOptions) ?? new();
        return new ConcurrentDictionary<string, T>(items, StringComparer.OrdinalIgnoreCase);
    }

    public async Task SaveAsync<T>(string registry, ConcurrentDictionary<string, T> data, CancellationToken ct = default) where T : class
    {
        await _cache.SetStringAsync(Key(registry), JsonSerializer.Serialize(data, JsonOptions), ct);
    }

    private static string Key(string registry) => $"registry:{registry}";
}
