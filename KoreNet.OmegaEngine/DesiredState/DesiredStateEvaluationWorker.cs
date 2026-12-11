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
/// The scale posture produced for one manifest by the last evaluation
/// cycle: the full <see cref="ScaleReconcileReport"/> plus when it was
/// computed. Never cached when the cycle produced no report — absent means
/// unevaluated, not clean.
/// </summary>
public sealed record ScaleReconcileEvaluation(
    string ManifestId,
    string ScopeKey,
    ScaleReconcileReport Report,
    DateTimeOffset EvaluatedAtUtc);

/// <summary>
/// Latest scale reconcile report per manifest — the runtime surface the
/// scale-control corpus binds to. Keyed by manifest id; a manifest whose
/// last cycle had no observed snapshot has no entry.
/// </summary>
public sealed class ScaleReconcileReportCache
{
    private readonly Dictionary<string, ScaleReconcileEvaluation> _latest = new(StringComparer.Ordinal);
    private readonly object _gate = new();

    public void Set(ScaleReconcileEvaluation evaluation)
    {
        lock (_gate) _latest[evaluation.ManifestId] = evaluation;
    }

    public ScaleReconcileEvaluation? Get(string manifestId)
    {
        lock (_gate) return _latest.TryGetValue(manifestId, out var e) ? e : null;
    }

    public IReadOnlyList<ScaleReconcileEvaluation> All()
    {
        lock (_gate) return _latest.Values.ToArray();
    }
}

/// <summary>
/// Periodic live DSM evaluation: snapshot each manifest's scope, run the
/// comparator, cache the result. One evaluation unit (<see cref="EvaluateOnceAsync"/>)
/// is separable from the timer so tests drive it deterministically.
///
/// When a scale-instruction store and report cache are supplied, each
/// successful cycle also reconciles the manifest's components against the
/// durable human scale-down corpus — this is the runtime path the
/// scale-control rule binds to, so an instruction binds on every cycle and
/// the approved floor holds whenever no instruction governs.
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
    TimeProvider? clock = null,
    IScaleInstructionStore? scaleInstructions = null,
    ScaleReconcileReportCache? scaleReports = null) : BackgroundService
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

        // Re-read the instruction corpus every cycle: instructions are
        // durable across reconciliations by construction, and a newly issued
        // or lapsed instruction must bind without a host restart.
        scaleInstructions?.Reload();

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

                if (snapshot is not null && scaleInstructions is not null && scaleReports is not null)
                {
                    var scaleReport = ReconcileScale(manifest, snapshot, scaleInstructions, now);
                    scaleReports.Set(new ScaleReconcileEvaluation(
                        manifest.ManifestId, manifest.ScopeKey, scaleReport, now));
                }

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

    /// <summary>
    /// Reconcile the manifest's components against the durable scale-down
    /// instruction set at <paramref name="nowUtc"/>. Targets are built by
    /// <see cref="ToScaleTargets"/> so live and on-demand evaluation apply
    /// identical mapping.
    /// </summary>
    private static ScaleReconcileReport ReconcileScale(
        DesiredStateManifest manifest,
        ActualStateSnapshot snapshot,
        IScaleInstructionStore instructions,
        DateTimeOffset nowUtc) =>
        ScaleInstructionReconciler.Reconcile(
            ToScaleTargets(manifest, snapshot), instructions.List(), nowUtc);

    /// <summary>
    /// Map manifest components to reconcile targets, overlaying observed
    /// desired replicas from the snapshot. The approved floor is
    /// <see cref="DesiredComponent.MinReplicas"/>; the approved target
    /// automation restores to is <see cref="DesiredComponent.MaxReplicas"/>.
    /// Desk membership resolves to the component namespace for Bank-scope
    /// manifests (each <c>bank-*</c> namespace is one member desk) or an
    /// explicit <c>korenet.io/desk</c> metadata pin; node membership to an
    /// explicit <c>korenet.io/node</c> pin. A component marked
    /// <c>korenet.io/membership: unresolved</c> is reconciled normally and
    /// flagged as a discovery issue — never silently exempted.
    /// </summary>
    public static IReadOnlyList<ScaleReconcileTarget> ToScaleTargets(
        DesiredStateManifest manifest,
        ActualStateSnapshot snapshot) =>
        manifest.Components
            .Select(c =>
            {
                var observed = snapshot.Components.FirstOrDefault(o =>
                    o.Kind == c.Kind
                    && string.Equals(o.Name, c.Name, StringComparison.Ordinal)
                    && string.Equals(o.Namespace, c.Namespace, StringComparison.Ordinal));
                return new ScaleReconcileTarget(
                    c.Name, c.Namespace, c.Kind, c.MinReplicas, c.MaxReplicas)
                {
                    ObservedReplicas = observed?.DesiredReplicas,
                    DeskId = c.Metadata.TryGetValue("korenet.io/desk", out var desk)
                        ? desk
                        : manifest.Scope == DesiredStateScope.Bank ? c.Namespace : null,
                    NodeName = c.Metadata.TryGetValue("korenet.io/node", out var node)
                        ? node
                        : null,
                    MembershipResolved = !string.Equals(
                        c.Metadata.GetValueOrDefault("korenet.io/membership"),
                        "unresolved", StringComparison.OrdinalIgnoreCase),
                };
            })
            .ToList();
}
