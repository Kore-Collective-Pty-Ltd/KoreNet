namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω03 OmegaUltra — hyper-scale optimisation and resilience.
/// </summary>
/// <remarks>
/// Performance claims are measured, not asserted (§5.5): an improvement is
/// reported only when a baseline and a reproducible measurement both exist.
/// Scheduling is dependency-aware — work items execute in topological waves,
/// and a cyclic workload is rejected rather than half-run. Resilience checks
/// flag components missing the required controls; a flag is a finding, never a
/// pass.
/// </remarks>
public sealed class OmegaUltraService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-03", "OmegaUltra",
        "Hyper-scale optimisation and resilience — measured performance and dependency-aware scheduling",
        ["observability-pipeline", "workload-scheduler"], new Dictionary<string, string>
        {
            ["metrics.v1"] = "performance-assessment",
            ["schedule.v1"] = "execution-waves",
        });

    public sealed record Metric(string Name, double Baseline, double? Measured, bool LowerIsBetter);

    public enum MetricVerdict { Improved, Regressed, Unchanged, Unmeasured }

    public sealed record PerformanceAssessment(
        IReadOnlyDictionary<string, MetricVerdict> Verdicts,
        int ImprovedCount);

    /// <summary>§5.1/§5.5 — verdicts only from baseline + measurement pairs.</summary>
    public PerformanceAssessment Assess(IReadOnlyList<Metric> metrics)
    {
        var verdicts = new Dictionary<string, MetricVerdict>(StringComparer.Ordinal);
        foreach (var m in metrics)
        {
            verdicts[m.Name] = m.Measured switch
            {
                null => MetricVerdict.Unmeasured,
                double v when !double.IsFinite(v) || !double.IsFinite(m.Baseline) => MetricVerdict.Unmeasured,
                double v when v == m.Baseline => MetricVerdict.Unchanged,
                double v => (m.LowerIsBetter ? v < m.Baseline : v > m.Baseline)
                    ? MetricVerdict.Improved
                    : MetricVerdict.Regressed,
            };
        }
        return new PerformanceAssessment(
            verdicts, verdicts.Values.Count(v => v == MetricVerdict.Improved));
    }

    /// <summary>
    /// §5.2 dependency-aware scheduling: work items are grouped into waves —
    /// every item in a wave has all dependencies in earlier waves, so waves
    /// run in parallel safely. Returns null on a cyclic workload.
    /// </summary>
    public IReadOnlyList<IReadOnlyList<string>>? Schedule(
        IReadOnlyDictionary<string, IReadOnlyList<string>> work /* item -> deps */)
    {
        var remaining = work.Keys.ToHashSet(StringComparer.Ordinal);
        var done = new HashSet<string>(StringComparer.Ordinal);
        var waves = new List<IReadOnlyList<string>>();

        while (remaining.Count > 0)
        {
            var wave = remaining
                .Where(w => work[w].All(d => done.Contains(d)))
                .Order(StringComparer.Ordinal).ToList();
            if (wave.Count == 0) return null; // unresolvable — cyclic or unknown dep
            // a dep outside the work set is unresolvable, not silently ignored
            if (remaining.Any(w => work[w].Any(d => !work.ContainsKey(d) && !done.Contains(d))))
                return null;
            waves.Add(wave);
            foreach (var w in wave) { remaining.Remove(w); done.Add(w); }
        }
        return waves;
    }

    public sealed record Measurement(string Metric, double Baseline, double Observed, double Tolerance);

    public sealed record ResilienceEvent(string EventId, bool Recovered, TimeSpan RecoveryTime);

    /// <summary>Every metric must improve on baseline beyond the tolerance band.</summary>
    public IReadOnlyList<string> VerifyPerformance(IReadOnlyList<Measurement> measurements)
    {
        var findings = new List<string>();
        foreach (var m in measurements)
        {
            if (!double.IsFinite(m.Baseline) || !double.IsFinite(m.Observed)
                || m.Baseline <= 0 || !double.IsFinite(m.Tolerance)
                || m.Tolerance < 0 || m.Tolerance >= 1)
            {
                findings.Add($"{m.Metric}: invalid measurement envelope");
                continue;
            }
            if (!(m.Observed <= m.Baseline * (1.0 - m.Tolerance)))
                findings.Add($"{m.Metric}: observed {m.Observed} not within " +
                             $"{m.Tolerance:P0} improvement of baseline {m.Baseline}");
        }
        return findings;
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

    /// <summary>§5.3 — required resilience controls per component; missing = finding.</summary>
    public IReadOnlyList<string> ResilienceFindings(
        IReadOnlyDictionary<string, IReadOnlyList<string>> components /* component -> controls present */)
    {
        var required = new[] { "circuit_breaker", "retry_policy", "dead_letter", "failover" };
        return components.SelectMany(kv => required
                .Where(r => !kv.Value.Contains(r, StringComparer.Ordinal))
                .Select(r => $"{kv.Key} missing {r}"))
            .ToList();
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var perf = Assess(
        [
            new Metric("latency_ms", 100, 80, LowerIsBetter: true),   // improved
            new Metric("throughput", 1000, 900, LowerIsBetter: false), // regressed
            new Metric("db_p99", 50, null, LowerIsBetter: true),       // unmeasured
        ]);

        var waves = Schedule(new Dictionary<string, IReadOnlyList<string>>
        {
            ["extract"] = [], ["transform"] = ["extract"], ["load"] = ["transform"], ["audit"] = ["extract"],
        });
        var cyclic = Schedule(new Dictionary<string, IReadOnlyList<string>>
        {
            ["a"] = ["b"], ["b"] = ["a"],
        });

        var findingsCount = ResilienceFindings(
            new Dictionary<string, IReadOnlyList<string>>
            {
                ["svc-a"] = ["circuit_breaker", "retry_policy", "dead_letter", "failover"],
                ["svc-b"] = ["retry_policy"],
            }).Count;
        var perfBand = VerifyPerformance(
        [
            new Measurement("p99", 100, 80, 0.15),   // improved 20% > 15% — pass
            new Measurement("tput", 1000, 900, 0.15), // regression — caught
        ]);
        var (recoveryScore, slaViolations) = VerifyResilience(
        [
            new ResilienceEvent("f1", true, TimeSpan.FromSeconds(30)),
            new ResilienceEvent("f2", true, TimeSpan.FromMinutes(10)),
            new ResilienceEvent("f3", false, TimeSpan.Zero),
        ], TimeSpan.FromMinutes(5));

        var operational = perf.Verdicts["latency_ms"] == MetricVerdict.Improved
                          && perf.Verdicts["throughput"] == MetricVerdict.Regressed
                          && perf.Verdicts["db_p99"] == MetricVerdict.Unmeasured
                          && waves is { Count: 3 }
                          && waves[1].Count == 2       // transform + audit parallel
                          && cyclic is null
                          && findingsCount == 3
                          && perfBand.Count == 1
                          && slaViolations.Count == 2
                          && recoveryScore is > 0m and < 1m;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed: scheduling or assessment logic incorrect" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["improved"] = perf.ImprovedCount.ToString(),
                ["waves"] = (waves?.Count ?? 0).ToString(),
            },
            findings,
            OmegaProbeDigest.Of(perf.Verdicts.Select(kv => $"{kv.Key}:{kv.Value}"))));
    }
}
