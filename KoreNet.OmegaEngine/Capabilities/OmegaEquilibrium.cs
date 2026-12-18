namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω16 OmegaEquilibrium — financial stability.
/// </summary>
/// <remarks>
/// Aggregates reconciliation breaks into a stability index: open BLOCKING and
/// HIGH-severity breaks drag the index toward zero; a fully-reconciled estate
/// scores 1.0. A stale open break beyond its SLA is escalated — silent aging
/// is how a variance becomes a loss.
/// </remarks>
public sealed class OmegaEquilibriumService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-16", "OmegaEquilibrium",
        "Financial stability — reconciliation-break posture and stability index",
        ["azure-sql.reconciliation"], new Dictionary<string, string>
        {
            ["recon.v1"] = "break-severity",
        });

    public sealed record Break(
        string Reference, string Severity, DateTimeOffset OpenedAt, DateTimeOffset? ClosedAt);

    public sealed record StabilityReport(
        decimal StabilityIndex,
        int OpenBreaks,
        int CriticalOpen,
        IReadOnlyList<string> StaleBreaks);

    /// <summary>Compute the stability index over reconciliation breaks.</summary>
    public StabilityReport Assess(
        IReadOnlyList<Break> breaks,
        DateTimeOffset now,
        TimeSpan breakSla)
    {
        var open = breaks.Where(b => b.ClosedAt is null).ToList();
        var stale = open.Where(b => b.OpenedAt < now - breakSla)
            .Select(b => $"{b.Reference} open since {b.OpenedAt:O}")
            .ToList();

        // Weighted drag: BLOCKING 0.4, HIGH 0.2, MEDIUM 0.1, LOW 0.05 each; a
        // stale break doubles its own weight. The index floors at zero.
        decimal drag = 0;
        foreach (var b in open)
        {
            var weight = b.Severity.ToUpperInvariant() switch
            {
                "BLOCKING" => 0.4m, "HIGH" => 0.2m,
                "MEDIUM" => 0.1m, "LOW" => 0.05m,
                _ => 0.4m, // unknown severity is treated as blocking, never assumed low-risk
            };
            if (b.OpenedAt < now - breakSla)
            {
                weight *= 2;
            }
            drag += weight;
        }

        var index = Math.Max(0m, 1m - drag);
        return new StabilityReport(
            index, open.Count,
            open.Count(b => b.Severity.ToUpperInvariant() is "BLOCKING" or "HIGH"
                || b.Severity.ToUpperInvariant() is not ("BLOCKING" or "HIGH" or "MEDIUM" or "LOW")), stale);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;
        var stable = Assess([], now, TimeSpan.FromHours(24));
        var degraded = Assess(
        [
            new("B1", "BLOCKING", now.AddHours(-2), null),
            new("B2", "MEDIUM", now.AddDays(-3), null),   // stale — doubles
            new("B3", "LOW", now.AddHours(-1), now),      // closed — no drag
        ], now, TimeSpan.FromHours(24));

        var operational = stable is { StabilityIndex: 1m, OpenBreaks: 0 }
                          && degraded is { OpenBreaks: 2, CriticalOpen: 1 }
                          && degraded.StabilityIndex < 0.5m
                          && degraded.StaleBreaks.Count == 1;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { $"self-verification failed: index={degraded.StabilityIndex}" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["stableIndex"] = stable.StabilityIndex.ToString("0.###"),
                ["degradedIndex"] = degraded.StabilityIndex.ToString("0.###"),
                ["staleDetected"] = degraded.StaleBreaks.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(degraded.StaleBreaks.Append(degraded.StabilityIndex.ToString()))));
    }
}
