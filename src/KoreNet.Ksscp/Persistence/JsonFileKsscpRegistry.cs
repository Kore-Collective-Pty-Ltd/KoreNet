using System.Text.Json;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Persistence;

/// <summary>
/// Durable <see cref="IKsscpRegistry{T}"/> backed by a single JSON file per
/// registry (one record per line is unnecessary — a snapshot document is written
/// atomically via temp-file + replace). Suitable for node-local persistence and
/// dev/test hosts; production fleet hosts should use PostgresKsscpRegistry.
/// </summary>
public sealed class JsonFileKsscpRegistry<T> : IKsscpRegistry<T>
{
    private static readonly JsonSerializerOptions Json = KsscpJson.Options;

    private readonly string _path;
    private readonly IKsscpEventSink _events;
    private readonly string _eventType;
    private readonly SemaphoreSlim _gate = new(1, 1);
    private readonly Dictionary<string, T> _records = new(StringComparer.OrdinalIgnoreCase);

    public string Name { get; }

    /// <param name="directory">Directory holding one <c>{name}.json</c> file per registry.</param>
    public JsonFileKsscpRegistry(string name, string directory, IKsscpEventSink events, string? eventType = null)
    {
        Name = name;
        _events = events;
        _eventType = eventType ?? $"KRPT.REGISTRY.{name.ToUpperInvariant()}_CHANGED";
        Directory.CreateDirectory(directory);
        _path = Path.Combine(directory, $"{name}.json");
        Load();
    }

    private void Load()
    {
        if (!File.Exists(_path))
            return;
        var json = File.ReadAllText(_path);
        if (string.IsNullOrWhiteSpace(json))
            return;
        var loaded = JsonSerializer.Deserialize<Dictionary<string, T>>(json, Json)
            ?? new Dictionary<string, T>();
        foreach (var kv in loaded)
            _records[kv.Key] = kv.Value;
    }

    private void Flush()
    {
        var tmp = _path + ".tmp";
        File.WriteAllText(tmp, JsonSerializer.Serialize(_records, Json));
        File.Move(tmp, _path, overwrite: true);
    }

    public async Task<T?> GetAsync(string id, CancellationToken ct = default)
    {
        await _gate.WaitAsync(ct);
        try
        {
            return _records.TryGetValue(id, out var r) ? r : default;
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task<IReadOnlyList<T>> ListAsync(CancellationToken ct = default)
    {
        await _gate.WaitAsync(ct);
        try
        {
            return _records.Values.ToArray();
        }
        finally
        {
            _gate.Release();
        }
    }

    public async Task PutAsync(string id, T record, string correlationId, CancellationToken ct = default)
    {
        await _gate.WaitAsync(ct);
        try
        {
            _records[id] = record;
            Flush();
        }
        finally
        {
            _gate.Release();
        }
        await _events.EmitAsync(new KsscpEvent
        {
            EventType = _eventType,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string> { ["registry"] = Name, ["recordId"] = id }
        }, ct);
    }
}
