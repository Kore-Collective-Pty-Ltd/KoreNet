using System.Collections.Concurrent;

namespace KoreAI.Integration.Module.Services;

public sealed class KoreAiPlatformIntegrationState
{
    private readonly ConcurrentDictionary<string, FeatureHistory> _features = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, PlatformModelRegistration> _models = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, string> _modelKeys = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentQueue<PlatformUsageEvent> _usage = new();
    private readonly ConcurrentDictionary<string, PredictionSnapshot> _predictions = new(StringComparer.OrdinalIgnoreCase);

    internal FeatureSnapshot WriteFeatures(
        string entityId,
        string entityType,
        IEnumerable<KeyValuePair<string, object>> features,
        DateTime timestampUtc)
    {
        var key = EntityKey(entityId, entityType);
        var history = _features.GetOrAdd(key, static _ => new FeatureHistory());
        lock (history.SyncRoot)
        {
            var previous = history.Snapshots
                .Where(snapshot => snapshot.TimestampUtc <= timestampUtc)
                .OrderByDescending(snapshot => snapshot.TimestampUtc)
                .ThenByDescending(snapshot => snapshot.Version)
                .FirstOrDefault();
            var merged = previous is null
                ? new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase)
                : CopyObjects(previous.Features);
            foreach (var feature in features)
                merged[feature.Key] = CloneValue(feature.Value);

            var snapshot = new FeatureSnapshot(++history.Version, timestampUtc, merged);
            history.Snapshots.Add(snapshot);
            return snapshot.Copy();
        }
    }

    internal FeatureSnapshot? GetFeatures(string entityId, string entityType, DateTime? asOfUtc)
    {
        if (!_features.TryGetValue(EntityKey(entityId, entityType), out var history)) return null;
        lock (history.SyncRoot)
        {
            return history.Snapshots
                .Where(snapshot => !asOfUtc.HasValue || snapshot.TimestampUtc <= asOfUtc.Value)
                .OrderByDescending(snapshot => snapshot.TimestampUtc)
                .ThenByDescending(snapshot => snapshot.Version)
                .FirstOrDefault()
                ?.Copy();
        }
    }

    internal bool TryGetModel(string modelId, out PlatformModelRegistration model)
    {
        if (_models.TryGetValue(modelId, out var stored))
        {
            model = stored.Copy();
            return true;
        }
        model = default!;
        return false;
    }

    internal bool TryGetModelByKey(string modelKey, out PlatformModelRegistration model)
    {
        if (_modelKeys.TryGetValue(modelKey, out var modelId)) return TryGetModel(modelId, out model);
        model = default!;
        return false;
    }

    internal bool TryAddModel(string modelKey, PlatformModelRegistration model)
    {
        if (!_modelKeys.TryAdd(modelKey, model.ModelId)) return false;
        if (_models.TryAdd(model.ModelId, model.Copy())) return true;
        _modelKeys.TryRemove(modelKey, out _);
        return false;
    }

    internal bool TryMarkDeployed(string modelId, DateTime deployedAtUtc)
    {
        while (_models.TryGetValue(modelId, out var current))
        {
            var updated = current with { Status = "deployed", DeployedAtUtc = deployedAtUtc };
            if (_models.TryUpdate(modelId, updated, current)) return true;
        }
        return false;
    }

    internal PlatformModelRegistration[] ListModels()
        => _models.Values.Select(model => model.Copy()).ToArray();

    internal void RecordUsage(PlatformUsageEvent usage, PredictionSnapshot? prediction)
    {
        _usage.Enqueue(usage);
        if (prediction is not null) _predictions[prediction.PredictionId] = prediction.Copy();
    }

    internal PlatformUsageEvent[] GetUsage(string? modelId = null, DateTime? fromUtc = null, DateTime? toUtc = null)
        => _usage.Where(item =>
                (string.IsNullOrWhiteSpace(modelId) || string.Equals(item.ModelId, modelId, StringComparison.OrdinalIgnoreCase)) &&
                (!fromUtc.HasValue || item.TimestampUtc >= fromUtc.Value) &&
                (!toUtc.HasValue || item.TimestampUtc <= toUtc.Value))
            .ToArray();

    internal bool TryGetPrediction(string predictionId, out PredictionSnapshot prediction)
    {
        if (_predictions.TryGetValue(predictionId, out var stored))
        {
            prediction = stored.Copy();
            return true;
        }
        prediction = default!;
        return false;
    }

    internal static Dictionary<string, object> CopyObjects(IEnumerable<KeyValuePair<string, object>> source)
        => source.ToDictionary(item => item.Key, item => CloneValue(item.Value), StringComparer.OrdinalIgnoreCase);

    internal static Dictionary<string, string> CopyStrings(IEnumerable<KeyValuePair<string, string>> source)
        => source.ToDictionary(item => item.Key, item => item.Value, StringComparer.OrdinalIgnoreCase);

    private static object CloneValue(object value)
        => value switch
        {
            IDictionary<string, object> dictionary => CopyObjects(
                dictionary.ToDictionary(item => item.Key, item => item.Value, StringComparer.OrdinalIgnoreCase)),
            IReadOnlyDictionary<string, object> dictionary => CopyObjects(dictionary),
            object[] array => array.Select(CloneValue).ToArray(),
            IEnumerable<object> sequence when value is not string => sequence.Select(CloneValue).ToArray(),
            _ => value
        };

    private static string EntityKey(string entityId, string entityType) => $"{entityType.Trim()}\u001f{entityId.Trim()}";

    private sealed class FeatureHistory
    {
        internal object SyncRoot { get; } = new();
        internal List<FeatureSnapshot> Snapshots { get; } = new();
        internal long Version { get; set; }
    }
}

internal sealed record FeatureSnapshot(long Version, DateTime TimestampUtc, IReadOnlyDictionary<string, object> Features)
{
    internal FeatureSnapshot Copy() => this with { Features = KoreAiPlatformIntegrationState.CopyObjects(Features) };
}

internal sealed record PlatformModelRegistration(
    string ModelId,
    string ModelName,
    string ModelVersion,
    string ModelType,
    string ArtifactPath,
    string Status,
    DateTime RegisteredAtUtc,
    DateTime? DeployedAtUtc,
    IReadOnlyDictionary<string, string> Metadata)
{
    internal PlatformModelRegistration Copy() => this with { Metadata = KoreAiPlatformIntegrationState.CopyStrings(Metadata) };
}

internal sealed record PlatformUsageEvent(DateTime TimestampUtc, string ModelId, bool Success, long LatencyMs);

internal sealed record PredictionSnapshot(
    string PredictionId,
    string ModelId,
    string ModelVersion,
    DateTime CreatedAtUtc,
    IReadOnlyDictionary<string, object> Features,
    IReadOnlyDictionary<string, object> Predictions,
    decimal Confidence)
{
    internal PredictionSnapshot Copy() => this with
    {
        Features = KoreAiPlatformIntegrationState.CopyObjects(Features),
        Predictions = KoreAiPlatformIntegrationState.CopyObjects(Predictions)
    };
}