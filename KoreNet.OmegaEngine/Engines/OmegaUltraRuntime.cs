using KoreNet.OmegaEngine.Capabilities;

namespace KoreNet.OmegaEngine.Engines;

/// <summary>
/// Live metrics feed for Ω03 OmegaUltra. Implementations pull measured values
/// from a live observability source; a feed that cannot be reached yields
/// Unmeasured entries — the assessment then honestly reports UNMEASURED,
/// never a fabricated number.
/// </summary>
public interface ILiveMetricsFeed
{
    /// <summary>Returns the measured value for the metric, or null when the
    /// source has no live value (translated to Measured=null).</summary>
    Task<double?> MeasureAsync(string metricName, CancellationToken ct = default);
}

/// <summary>HTTP metrics endpoint feed: GET {endpoint}/{metric} returns a
/// JSON {"value": n} or a bare number. Any failure → null (unmeasured).</summary>
public sealed class HttpMetricsFeed : ILiveMetricsFeed
{
    private readonly HttpClient _http;
    private readonly string _endpointBase;

    public HttpMetricsFeed(HttpClient http, string endpointBase)
    {
        _http = http;
        _endpointBase = endpointBase.TrimEnd('/');
    }

    public async Task<double?> MeasureAsync(string metricName, CancellationToken ct = default)
    {
        try
        {
            var text = await _http.GetStringAsync($"{_endpointBase}/{Uri.EscapeDataString(metricName)}", ct);
            text = text.Trim();
            if (text.StartsWith('{'))
            {
                using var doc = System.Text.Json.JsonDocument.Parse(text);
                if (doc.RootElement.TryGetProperty("value", out var v) && v.TryGetDouble(out var d))
                    return d;
                return null;
            }
            return double.TryParse(text, System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out var bare) ? bare : null;
        }
        catch (OperationCanceledException) { throw; }
        catch { return null; }
    }
}

/// <summary>Feeds a live metrics source into an assessment: declared baselines
/// are paired with live measurements; absent measurements stay Unmeasured.</summary>
public sealed class LiveMetricsAssessor
{
    private readonly ILiveMetricsFeed _feed;

    public LiveMetricsAssessor(ILiveMetricsFeed feed) => _feed = feed;

    public async Task<OmegaUltraService.PerformanceAssessment> AssessAsync(
        IReadOnlyList<OmegaUltraService.Metric> declared,
        CancellationToken ct = default)
    {
        var fed = new List<OmegaUltraService.Metric>();
        foreach (var m in declared)
        {
            var measured = await _feed.MeasureAsync(m.Name, ct);
            fed.Add(m with { Measured = measured });
        }
        return new OmegaUltraService().Assess(fed);
    }
}

/// <summary>
/// Real workload scheduling over Ω03's dependency-aware waves: work items are
/// dispatched wave-by-wave in dependency order; a wave runs its items through
/// the injected handler; a failed wave halts scheduling of all dependent later
/// waves — partial execution is reported honestly, never claimed complete.
/// </summary>
public sealed class WorkloadScheduler
{
    public enum WaveStatus { Succeeded, Failed, SkippedDependencyFailure }

    public sealed record WaveResult(
        int WaveIndex, IReadOnlyList<string> Items, WaveStatus Status,
        IReadOnlyList<string> FailedItems);

    public sealed record ScheduleRun(
        bool Completed,
        IReadOnlyList<WaveResult> Waves,
        string Summary);

    /// <param name="handler">Executes one work item; returns true on success.</param>
    public async Task<ScheduleRun> RunAsync(
        IReadOnlyList<IReadOnlyList<string>> waves,
        Func<string, CancellationToken, Task<bool>> handler,
        CancellationToken ct = default)
    {
        var results = new List<WaveResult>();
        var dependencyFailed = false;

        for (var i = 0; i < waves.Count; i++)
        {
            var items = waves[i];
            if (dependencyFailed)
            {
                results.Add(new(i, items, WaveStatus.SkippedDependencyFailure, items));
                continue;
            }

            var failedItems = new List<string>();
            foreach (var item in items)
            {
                bool ok;
                try { ok = await handler(item, ct); }
                catch (OperationCanceledException) { throw; }
                catch { ok = false; }
                if (!ok) failedItems.Add(item);
            }

            var status = failedItems.Count == 0 ? WaveStatus.Succeeded : WaveStatus.Failed;
            if (status == WaveStatus.Failed) dependencyFailed = true;
            results.Add(new(i, items, status, failedItems));
        }

        var completed = !dependencyFailed && results.All(r => r.Status == WaveStatus.Succeeded);
        var skipped = results.Count(r => r.Status == WaveStatus.SkippedDependencyFailure);
        return new ScheduleRun(completed, results,
            completed
                ? $"{results.Count} waves completed"
                : $"halted: {results.Count(r => r.Status == WaveStatus.Failed)} failed wave(s), {skipped} wave(s) skipped on dependency failure");
    }
}
