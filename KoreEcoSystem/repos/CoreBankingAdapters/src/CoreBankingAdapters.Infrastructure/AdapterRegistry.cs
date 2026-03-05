using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;
using CoreBankingAdapters.Core;

namespace CoreBankingAdapters.Infrastructure;

/// <summary>
/// Thread-safe in-memory registry for core banking adapters.
/// Enforces fail-closed semantics: unconfigured adapters refuse all operations.
/// </summary>
public sealed class AdapterRegistry
{
    private readonly ConcurrentDictionary<string, ICoreAdapter> _adapters = new(StringComparer.OrdinalIgnoreCase);
    private readonly ILogger<AdapterRegistry> _logger;

    public AdapterRegistry(ILogger<AdapterRegistry> logger) => _logger = logger;

    public void Register(ICoreAdapter adapter)
    {
        ArgumentNullException.ThrowIfNull(adapter);
        if (string.IsNullOrWhiteSpace(adapter.AdapterName))
            throw new ArgumentException("Adapter name is required.");

        if (_adapters.TryAdd(adapter.AdapterName, adapter))
        {
            _logger.LogInformation("Registered adapter: {Name}, Configured: {Configured}", adapter.AdapterName, adapter.IsConfigured);
        }
        else
        {
            _logger.LogWarning("Adapter already registered: {Name}", adapter.AdapterName);
        }
    }

    public ICoreAdapter? GetAdapter(string name)
    {
        _adapters.TryGetValue(name, out var adapter);
        return adapter;
    }

    public IReadOnlyList<string> GetRegisteredAdapters()
        => _adapters.Keys.ToList().AsReadOnly();

    public IReadOnlyList<string> GetConfiguredAdapters()
        => _adapters.Where(kvp => kvp.Value.IsConfigured).Select(kvp => kvp.Key).ToList().AsReadOnly();

    public async Task<IReadOnlyDictionary<string, AdapterHealthResult>> CheckAllHealthAsync(CancellationToken ct = default)
    {
        var results = new ConcurrentDictionary<string, AdapterHealthResult>(StringComparer.OrdinalIgnoreCase);

        await Parallel.ForEachAsync(_adapters, ct, async (kvp, token) =>
        {
            try
            {
                var result = await kvp.Value.HealthCheckAsync(token);
                results[kvp.Key] = result;
            }
            catch (Exception ex)
            {
                results[kvp.Key] = new AdapterHealthResult(false, kvp.Key, ex.Message);
                _logger.LogError(ex, "Health check failed for adapter: {Name}", kvp.Key);
            }
        });

        return results;
    }

    public int Count => _adapters.Count;
    public int ConfiguredCount => _adapters.Count(kvp => kvp.Value.IsConfigured);
}
