namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// The verdict of a desired-vs-actual comparison. <see cref="Converged"/>
/// means every required desired component is present and within its asserted
/// bounds. <see cref="Diverged"/> means at least one required component is
/// missing or drifted (or, under strict mode, an undeclared component exists).
/// <see cref="Incomplete"/> means the snapshot carried no observations at
/// all — an empty capture is evidence of a broken feed, never of convergence.
/// </summary>
public enum ConvergenceStatus { Converged, Diverged, Incomplete }

/// <summary>A desired component absent from observed state.</summary>
public sealed record MissingComponent(DesiredComponent Desired);

/// <summary>
/// An observed component the manifest does not declare. Informational by
/// default — undeclared workloads are common — but counted as divergence in
/// strict mode, where the manifest claims to be the complete desired state.
/// </summary>
public sealed record ExtraComponent(ObservedComponent Observed);

/// <summary>
/// A component present in both states whose observed form differs from the
/// assertion. <see cref="Differences"/> lists every detected difference, not
/// just the first — a report that hides the second drift is incomplete
/// evidence.
/// </summary>
public sealed record DriftedComponent(
    DesiredComponent Desired,
    ObservedComponent Observed,
    IReadOnlyList<string> Differences);

/// <summary>Aggregate counts for the report header.</summary>
public sealed record DivergenceSummary(
    int DesiredCount,
    int ObservedCount,
    int MissingCount,
    int ExtraCount,
    int DriftedCount,
    int WarningCount);

/// <summary>
/// The outcome of <see cref="DesiredStateComparator.Compare"/> — the input to
/// Ω07 OmegaConvergence. Every list is ordered deterministically so the same
/// manifest and snapshot always produce the same report, and the snapshot's
/// parse warnings travel with the verdict.
/// </summary>
public sealed record DivergenceReport(
    ConvergenceStatus OverallStatus,
    IReadOnlyList<MissingComponent> MissingComponents,
    IReadOnlyList<ExtraComponent> ExtraComponents,
    IReadOnlyList<DriftedComponent> DriftedComponents,
    DivergenceSummary Summary,
    IReadOnlyList<string> Warnings);

/// <summary>
/// Pure desired-vs-actual comparison. Matching is by the identity triple
/// (Kind, Namespace, Name); there is no I/O and no clock access — the report
/// is a function of its two inputs, so it can be recomputed and re-verified
/// by any party holding the same manifest and snapshot.
/// </summary>
public static class DesiredStateComparator
{
    /// <summary>Identity triple — two components are the same entity only if all three match.</summary>
    private readonly record struct ComponentKey(
        DesiredComponentKind Kind, string Namespace, string Name);

    /// <summary>
    /// Compare a manifest against a snapshot.
    /// </summary>
    /// <param name="manifest">The desired state.</param>
    /// <param name="snapshot">The observed state.</param>
    /// <param name="strict">When true, undeclared observed components count as
    /// divergence; when false (default) they are reported as informational
    /// extras only.</param>
    public static DivergenceReport Compare(
        DesiredStateManifest manifest,
        ActualStateSnapshot snapshot,
        bool strict = false)
    {
        var observed = new Dictionary<ComponentKey, ObservedComponent>();
        var warnings = new List<string>(snapshot.Warnings);
        foreach (var component in snapshot.Components)
        {
            var key = new ComponentKey(component.Kind, component.Namespace, component.Name);
            if (!observed.TryAdd(key, component))
            {
                warnings.Add(
                    $"duplicate observed component {component.Kind}/{component.Namespace}/{component.Name} — first observation kept");
            }
        }

        var missing = new List<MissingComponent>();
        var drifted = new List<DriftedComponent>();

        foreach (var desired in manifest.Components
                     .OrderBy(c => c.Kind.ToString(), StringComparer.Ordinal)
                     .ThenBy(c => c.Namespace, StringComparer.Ordinal)
                     .ThenBy(c => c.Name, StringComparer.Ordinal))
        {
            var key = new ComponentKey(desired.Kind, desired.Namespace, desired.Name);
            if (!observed.TryGetValue(key, out var actual) || !actual.Present)
            {
                missing.Add(new MissingComponent(desired));
                continue;
            }

            var differences = DetectDifferences(desired, actual);
            if (differences.Count > 0)
            {
                drifted.Add(new DriftedComponent(desired, actual, differences));
            }
        }

        var declaredKeys = manifest.Components
            .Select(d => new ComponentKey(d.Kind, d.Namespace, d.Name))
            .ToHashSet();
        var extras = snapshot.Components
            .Where(c => c.Present && !declaredKeys.Contains(new ComponentKey(c.Kind, c.Namespace, c.Name)))
            .OrderBy(c => c.Kind.ToString(), StringComparer.Ordinal)
            .ThenBy(c => c.Namespace, StringComparer.Ordinal)
            .ThenBy(c => c.Name, StringComparer.Ordinal)
            .Select(c => new ExtraComponent(c))
            .ToList();

        var status = snapshot.Components.Count == 0
            ? ConvergenceStatus.Incomplete
            : missing.Any(m => m.Desired.Required)
              || drifted.Count > 0
              || (strict && extras.Count > 0)
                ? ConvergenceStatus.Diverged
                : ConvergenceStatus.Converged;

        return new DivergenceReport(
            status,
            missing,
            extras,
            drifted,
            new DivergenceSummary(
                manifest.Components.Count, snapshot.Components.Count,
                missing.Count, extras.Count, drifted.Count, warnings.Count),
            warnings);
    }

    /// <summary>
    /// Every detected difference between the desired assertion and the
    /// observation: image mismatch, replica counts outside the declared
    /// bounds, partial readiness, and missing or differing metadata keys.
    /// </summary>
    private static List<string> DetectDifferences(DesiredComponent desired, ObservedComponent actual)
    {
        var differences = new List<string>();

        if (desired.ExpectedImage is not null
            && !string.Equals(desired.ExpectedImage, actual.Image, StringComparison.Ordinal))
        {
            differences.Add(
                $"image: expected '{desired.ExpectedImage}', observed '{actual.Image ?? "<none>"}'");
        }

        if (actual.DesiredReplicas < desired.MinReplicas)
        {
            differences.Add(
                $"desired replicas {actual.DesiredReplicas} below minimum {desired.MinReplicas}");
        }
        if (actual.DesiredReplicas > desired.MaxReplicas)
        {
            differences.Add(
                $"desired replicas {actual.DesiredReplicas} above maximum {desired.MaxReplicas}");
        }
        if (actual.ReadyReplicas < desired.MinReplicas)
        {
            differences.Add(
                $"ready replicas {actual.ReadyReplicas} below minimum {desired.MinReplicas}");
        }
        if (actual.ReadyReplicas < actual.DesiredReplicas)
        {
            differences.Add(
                $"ready replicas {actual.ReadyReplicas} behind desired {actual.DesiredReplicas} — not fully ready");
        }

        foreach (var (key, expectedValue) in desired.Metadata.OrderBy(kv => kv.Key, StringComparer.Ordinal))
        {
            if (!actual.Metadata.TryGetValue(key, out var observedValue))
            {
                differences.Add($"missing metadata key '{key}'");
            }
            else if (expectedValue.Length > 0
                     && !string.Equals(expectedValue, observedValue, StringComparison.Ordinal))
            {
                differences.Add($"metadata '{key}': expected '{expectedValue}', observed '{observedValue}'");
            }
        }

        return differences;
    }
}
