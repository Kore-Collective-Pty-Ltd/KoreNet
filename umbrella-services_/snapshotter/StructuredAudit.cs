using System.Text.Json;
using System.Text.Json.Nodes;

namespace UmbrellaSnapshotter;

public static class StructuredAudit
{
    private static readonly JsonSerializerOptions SerializerOptions = new() { WriteIndented = false };

    public static void Emit(
        string eventType,
        string severity,
        string status,
        string correlationId,
        bool executionPerformed,
        JsonObject? details = null,
        string? error = null)
    {
        var envelope = new JsonObject
        {
            ["eventType"] = eventType,
            ["source"] = "umbrella-snapshotter",
            ["severity"] = severity,
            ["timestampUtc"] = DateTimeOffset.UtcNow.ToString("O"),
            ["correlationId"] = correlationId,
            ["causationId"] = correlationId,
            ["status"] = status,
            ["executionPerformed"] = executionPerformed
        };
        if (details is not null)
        {
            foreach (var property in details)
            {
                if (envelope.ContainsKey(property.Key)) continue;
                envelope[property.Key] = property.Value?.DeepClone();
            }
        }
        if (!string.IsNullOrWhiteSpace(error)) envelope["error"] = error;
        Console.WriteLine(envelope.ToJsonString(SerializerOptions));
    }
}

public sealed class SnapshotRuntimeState
{
    private readonly object _gate = new();
    private JsonObject? _latestEnvelope;
    private string? _lastError;
    private DateTimeOffset? _lastSuccessUtc;
    private DateTimeOffset? _lastAttemptUtc;
    private long _successCount;
    private long _failureCount;

    public void RecordSuccess(JsonObject envelope)
    {
        lock (_gate)
        {
            _latestEnvelope = (JsonObject)envelope.DeepClone();
            _lastSuccessUtc = DateTimeOffset.UtcNow;
            _lastAttemptUtc = _lastSuccessUtc;
            _lastError = null;
            _successCount++;
        }
    }

    public void RecordFailure(string error)
    {
        lock (_gate)
        {
            _lastAttemptUtc = DateTimeOffset.UtcNow;
            _lastError = error;
            _failureCount++;
        }
    }

    public SnapshotStatusSnapshot GetStatus()
    {
        lock (_gate)
        {
            return new SnapshotStatusSnapshot(
                _latestEnvelope is null ? null : (JsonObject)_latestEnvelope.DeepClone(),
                _lastSuccessUtc,
                _lastAttemptUtc,
                _lastError,
                _successCount,
                _failureCount);
        }
    }
}

public sealed record SnapshotStatusSnapshot(
    JsonObject? LatestEnvelope,
    DateTimeOffset? LastSuccessUtc,
    DateTimeOffset? LastAttemptUtc,
    string? LastError,
    long SuccessCount,
    long FailureCount);
