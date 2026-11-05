using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// The result of one live evaluation cycle for one manifest. Snapshot
/// availability is reported honestly — an unavailable snapshot is a distinct
/// outcome from a converged or diverged comparison, never silently folded in.
/// </summary>
public sealed record DesiredStateEvaluation(
    string ManifestId,
    string ScopeKey,
    bool SnapshotAvailable,
    DivergenceReport? Report,
    string? UnavailableReason,
    DateTimeOffset EvaluatedAtUtc);

/// <summary>
/// Latest live evaluation per manifest. Keyed by manifest id; a manifest that
/// has never been evaluated has no entry — the host answers 404 rather than a
/// fabricated report.
/// </summary>
public sealed class DesiredStateReportCache
{
    private readonly Dictionary<string, DesiredStateEvaluation> _latest = new(StringComparer.Ordinal);
    private readonly object _gate = new();

    public void Set(DesiredStateEvaluation evaluation)
    {
        lock (_gate) _latest[evaluation.ManifestId] = evaluation;
    }

    public DesiredStateEvaluation? Get(string manifestId)
    {
        lock (_gate) return _latest.TryGetValue(manifestId, out var e) ? e : null;
    }

    public IReadOnlyList<DesiredStateEvaluation> All()
    {
        lock (_gate) return _latest.Values.ToArray();
    }
}

/// <summary>
/// Periodic live DSM evaluation: snapshot each manifest's scope, run the
/// comparator, cache the result. One evaluation unit (<see cref="EvaluateOnceAsync"/>)
/// is separable from the timer so tests drive it deterministically.
///
/// Fail closed: an unavailable snapshot produces a report marked
/// SNAPSHOT_UNAVAILABLE for that manifest and the cycle continues — one bad
/// scope never stalls the others, and nothing is ever reported as converged
/// on a stale snapshot.
/// </summary>
public sealed class DesiredStateEvaluationWorker(
    IDesiredStateManifestStore manifests,
    IActualStateSnapshotSource snapshots,
    DesiredStateEvaluator evaluator,
    DesiredStateReportCache cache,
    ILogger<DesiredStateEvaluationWorker> logger,
    TimeProvider? clock = null) : BackgroundService
{
    private readonly TimeProvider _clock = clock ?? TimeProvider.System;

    /// <summary>Interval between evaluation cycles; 5 minutes default.</summary>
    public TimeSpan Interval { get; init; } = TimeSpan.FromMinutes(5);

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        // Evaluate immediately, then on the interval — a host that just started
        // should not sit blind for a whole interval.
        while (!stoppingToken.IsCancellationRequested)
        {
            await EvaluateOnceAsync(stoppingToken).ConfigureAwait(false);
            try
            {
                await Task.Delay(Interval, _clock, stoppingToken).ConfigureAwait(false);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                return;
            }
        }
    }

    /// <summary>
    /// Evaluate every loaded manifest once and cache each result. Returns the
    /// evaluations produced (useful for tests and for a synchronous refresh
    /// endpoint).
    /// </summary>
    public async Task<IReadOnlyList<DesiredStateEvaluation>> EvaluateOnceAsync(
        CancellationToken ct = default)
    {
        var results = new List<DesiredStateEvaluation>();
        foreach (var manifest in manifests.List())
        {
            ct.ThrowIfCancellationRequested();
            var now = _clock.GetUtcNow();
            try
            {
                var snapshot = await snapshots.GetAsync(manifest.ScopeKey, ct).ConfigureAwait(false);
                var evaluation = snapshot is null
                    ? new DesiredStateEvaluation(
                        manifest.ManifestId, manifest.ScopeKey, false, null,
                        "SNAPSHOT_UNAVAILABLE", now)
                    : new DesiredStateEvaluation(
                        manifest.ManifestId, manifest.ScopeKey, true,
                        evaluator.Evaluate(manifest, snapshot), null, now);
                cache.Set(evaluation);
                results.Add(evaluation);

                if (evaluation.Report is { } report)
                {
                    logger.LogInformation(
                        "DSM evaluation {ManifestId} ({ScopeKey}): {Status} — " +
                        "{Missing} missing, {Extra} extra, {Drifted} drifted",
                        manifest.ManifestId, manifest.ScopeKey, report.OverallStatus,
                        report.Summary.MissingCount, report.Summary.ExtraCount, report.Summary.DriftedCount);
                }
                else
                {
                    logger.LogWarning(
                        "DSM evaluation {ManifestId} ({ScopeKey}): SNAPSHOT_UNAVAILABLE",
                        manifest.ManifestId, manifest.ScopeKey);
                }
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                logger.LogError(ex, "DSM evaluation failed for {ManifestId}", manifest.ManifestId);
                var evaluation = new DesiredStateEvaluation(
                    manifest.ManifestId, manifest.ScopeKey, false, null,
                    "EVALUATION_ERROR", now);
                cache.Set(evaluation);
                results.Add(evaluation);
            }
        }

        return results;
    }
}
