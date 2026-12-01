using System.Collections.Concurrent;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace KoreNet.Canonical.Functions.Shared;

/// <summary>
/// Minimal record store for canonical functions: approvals, BPM cases, project ledgers,
/// incidents, evidence and quarantine state. Keyed by (kind, id); records are JSON.
/// </summary>
public interface ICanonicalRecordStore
{
    Task<JsonObject?> GetAsync(string kind, string id, CancellationToken ct);

    Task PutAsync(string kind, string id, JsonObject record, CancellationToken ct);

    Task<IReadOnlyList<JsonObject>> ListAsync(string kind, CancellationToken ct);
}

/// <summary>In-memory store. Volatile by design — select jsonfile or a durable store in deploy.</summary>
public sealed class InMemoryCanonicalRecordStore : ICanonicalRecordStore
{
    private readonly ConcurrentDictionary<string, JsonObject> _records = new(StringComparer.Ordinal);

    private static string Key(string kind, string id) => kind + "|" + id;

    public Task<JsonObject?> GetAsync(string kind, string id, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        return Task.FromResult(_records.TryGetValue(Key(kind, id), out var record)
            ? (JsonObject?)record.DeepClone()
            : null);
    }

    public Task PutAsync(string kind, string id, JsonObject record, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        ArgumentNullException.ThrowIfNull(record);
        _records[Key(kind, id)] = (JsonObject)record.DeepClone();
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<JsonObject>> ListAsync(string kind, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var prefix = kind + "|";
        IReadOnlyList<JsonObject> list = _records
            .Where(pair => pair.Key.StartsWith(prefix, StringComparison.Ordinal))
            .Select(pair => (JsonObject)pair.Value.DeepClone())
            .ToArray();
        return Task.FromResult(list);
    }
}

/// <summary>File-backed store: one JSON file per record under {root}/{kind}/{id}.json.</summary>
public sealed class JsonFileCanonicalRecordStore(string root) : ICanonicalRecordStore
{
    private static readonly JsonSerializerOptions Json = new() { WriteIndented = true };
    private readonly SemaphoreSlim _gate = new(1, 1);

    private string PathFor(string kind, string id)
    {
        var safe = string.Concat(id.Select(c => char.IsLetterOrDigit(c) || c is '-' or '_' or '.' ? c : '_'));
        return Path.Combine(root, kind, safe + ".json");
    }

    public async Task<JsonObject?> GetAsync(string kind, string id, CancellationToken ct)
    {
        var path = PathFor(kind, id);
        if (!File.Exists(path))
        {
            return null;
        }

        await _gate.WaitAsync(ct);
        try
        {
            await using var stream = File.OpenRead(path);
            return await JsonSerializer.DeserializeAsync<JsonObject>(stream, cancellationToken: ct);
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task PutAsync(string kind, string id, JsonObject record, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(record);
        var path = PathFor(kind, id);
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        await _gate.WaitAsync(ct);
        try
        {
            var tmp = path + ".tmp";
            await File.WriteAllTextAsync(tmp, record.ToJsonString(Json), ct);
            File.Move(tmp, path, overwrite: true);
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task<IReadOnlyList<JsonObject>> ListAsync(string kind, CancellationToken ct)
    {
        var dir = Path.Combine(root, kind);
        if (!Directory.Exists(dir))
        {
            return [];
        }

        var records = new List<JsonObject>();
        foreach (var file in Directory.EnumerateFiles(dir, "*.json"))
        {
            ct.ThrowIfCancellationRequested();
            await _gate.WaitAsync(ct);
            try
            {
                await using var stream = File.OpenRead(file);
                var record = await JsonSerializer.DeserializeAsync<JsonObject>(stream, cancellationToken: ct);
                if (record is not null)
                {
                    records.Add(record);
                }
            }
            finally
            {
                _gate.Release();
            }
        }

        return records;
    }
}
