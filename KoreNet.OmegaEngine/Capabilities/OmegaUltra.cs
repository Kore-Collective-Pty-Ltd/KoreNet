namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω03 OmegaUltra — performance and resilience.
/// </summary>
/// <remarks>
/// Measures optimisation evidence the way certification needs it: a claimed
/// improvement must beat the baseline by a measurable margin within tolerance,
/// and resilience is scored on verified recovery, not on absence of recorded
/// failures.
/// </remarks>
public sealed class OmegaUltraService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-03", "OmegaUltra",
        "Performance and resilience — measured optimisation against baseline",
        ["observability-pipeline"], new Dictionary<string, string>
        {
            ["performance.v1"] = "baseline-measurement",
        });

    public sealed record Measurement(string Metric, double Baseline, double Observed, double Tolerance);

    public sealed record ResilienceEvent(string EventId, bool Recovered, TimeSpan RecoveryTime);

    /// <summary>Every metric must improve on baseline beyond the tolerance band.</summary>
    public IReadOnlyList<string> VerifyPerformance(IReadOnlyList<Measurement> measurements)
    {
        return measurements
            .Where(m => !(m.Observed <= m.Baseline * (1.0 - m.Tolerance)))
            .Select(m => $"{m.Metric}: observed {m.Observed} not within " +
                         $"{m.Tolerance:P0} improvement of baseline {m.Baseline}")
            .ToList();
    }

    /// <summary>Resilience score: fraction recovered within the SLA window.</summary>
    public (decimal Score, IReadOnlyList<string> Violations) VerifyResilience(
        IReadOnlyList<ResilienceEvent> events, TimeSpan sla)
    {
        var violations = events
            .Where(e => !e.Recovered || e.RecoveryTime > sla)
            .Select(e => $"{e.EventId}: {(e.Recovered ? $"recovery {e.RecoveryTime} exceeded SLA {sla}" : "not recovered")}")
            .ToList();

        var score = events.Count == 0
            ? 0m
            : events.Count(e => e.Recovered && e.RecoveryTime <= sla) / (decimal)events.Count;
        return (score, violations);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var perfFindings = VerifyPerformance(
        [
            new("latency_p99", 100, 80, 0.15),   // improved 20% > 15% — pass
            new("throughput", 1000, 900, 0.15),  // regression — caught
        ]);
        var (score, resilienceFindings) = VerifyResilience(
        [
            new("f1", true, TimeSpan.FromSeconds(30)),
            new("f2", true, TimeSpan.FromMinutes(10)), // exceeded SLA — caught
            new("f3", false, TimeSpan.Zero),           // not recovered — caught
        ], TimeSpan.FromMinutes(5));

        var operational = perfFindings.Count == 1
                          && resilienceFindings.Count == 2
                          && score is > 0m and < 1m;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["perfFindings"] = perfFindings.Count.ToString(),
                ["resilienceScore"] = score.ToString("0.###"),
            },
            findings,
            OmegaProbeDigest.Of(perfFindings.Concat(resilienceFindings))));
    }
}
