using KoreNet.Config.Core.Models;

namespace KoreNet.Config.Infrastructure;

/// <summary>In-memory configuration store for development and testing.</summary>
public sealed class InMemoryConfigStore
{
    private readonly Dictionary<string, Dictionary<string, string>> _store = new(StringComparer.OrdinalIgnoreCase);

    public void Set(string section, string key, string value)
    {
        if (!_store.TryGetValue(section, out var sectionDict))
        {
            sectionDict = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            _store[section] = sectionDict;
        }
        sectionDict[key] = value;
    }

    public string? Get(string section, string key)
    {
        if (_store.TryGetValue(section, out var sectionDict) && sectionDict.TryGetValue(key, out var value))
            return value;
        return null;
    }

    public IReadOnlyDictionary<string, string> GetSection(string section)
    {
        if (_store.TryGetValue(section, out var sectionDict))
            return sectionDict;
        return new Dictionary<string, string>();
    }
}
