namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω07 OmegaConvergence — cross-system state convergence.
/// </summary>
/// <remarks>
/// Compares a desired-state manifest against observed state and classifies
/// every entry: CONVERGED, DRIFTED, MISSING_ACTUAL, MISSING_DESIRED or INVALID_EVIDENCE. Nothing
/// is converged by assertion — an entry converges only when desired and actual
/// digests match.
/// </remarks>
public sealed class OmegaConvergenceService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-07", "OmegaConvergence",
        "Cross-system state convergence — desired vs actual reconciliation",
        ["desired-state-manifest"], new Dictionary<string, string>
        {
            ["manifest.v1"] = "state-digest",
        });

    public enum EntryState { Converged, Drifted, MissingActual, MissingDesired, InvalidEvidence }

    public sealed record ConvergenceEntry(string Key, string DesiredDigest, string? ActualDigest, EntryState State);
    public sealed record ConvergenceReport(IReadOnlyList<ConvergenceEntry> Entries, int ConvergedCount, bool FullyConverged);

    public ConvergenceReport Converge(
        IReadOnlyDictionary<string, string> desired,
        IReadOnlyDictionary<string, string> actual)
    {
        // Do not allow a caller's case-insensitive dictionary comparer to
        // collapse identities that the canonical registry treats as distinct.
        var expected = desired.ToDictionary(kv => kv.Key, kv => kv.Value, StringComparer.Ordinal);
        var observed = actual.ToDictionary(kv => kv.Key, kv => kv.Value, StringComparer.Ordinal);
        var entries = new List<ConvergenceEntry>();

        foreach (var (key, desiredDigest) in expected.OrderBy(kv => kv.Key, StringComparer.Ordinal))
        {
            var hasActual = observed.TryGetValue(key, out var actualDigest);
            var state = string.IsNullOrWhiteSpace(key) || string.IsNullOrWhiteSpace(desiredDigest)
                || (hasActual && string.IsNullOrWhiteSpace(actualDigest))
                ? EntryState.InvalidEvidence
                : !hasActual
                    ? EntryState.MissingActual
                    : string.Equals(desiredDigest, actualDigest, StringComparison.Ordinal)
                        ? EntryState.Converged
                        : EntryState.Drifted;
            entries.Add(new(key, desiredDigest, actualDigest, state));
        }

        foreach (var key in observed.Keys.Where(k => !expected.ContainsKey(k)).Order(StringComparer.Ordinal))
        {
            var state = string.IsNullOrWhiteSpace(key) || string.IsNullOrWhiteSpace(observed[key])
                ? EntryState.InvalidEvidence : EntryState.MissingDesired;
            entries.Add(new(key, string.Empty, observed[key], state));
        }

        var converged = entries.Count(e => e.State == EntryState.Converged);
        return new ConvergenceReport(entries, converged, converged == entries.Count && entries.Count > 0);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var report = Converge(
            new Dictionary<string, string> { ["a"] = "d1", ["b"] = "d2", ["c"] = "d3" },
            new Dictionary<string, string> { ["a"] = "d1", ["b"] = "dX", ["d"] = "d4" });

        var operational = report.ConvergedCount == 1
                          && report.Entries.Count(e => e.State == EntryState.Drifted) == 1
                          && report.Entries.Count(e => e.State == EntryState.MissingActual) == 1
                          && report.Entries.Count(e => e.State == EntryState.MissingDesired) == 1
                          && !report.FullyConverged;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { $"self-verification failed: {report.ConvergedCount}/{report.Entries.Count} converged" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["converged"] = report.ConvergedCount.ToString(),
                ["entries"] = report.Entries.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(report.Entries.Select(e => $"{e.Key}:{e.State}"))));
    }
}
