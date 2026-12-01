using KoreNet.OmegaEngine.Capabilities;

namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// Desired State Manifest evaluation — the implementation behind the
/// "desired-state-manifest" dependency declared by Ω01 OmegaTranscendental and
/// Ω07 OmegaConvergence.
/// </summary>
/// <remarks>
/// The DSM is a subsystem service, not a numbered capability: the certified
/// registry is exactly Ω01–Ω20, and this evaluator exists so those
/// capabilities' declared dependency resolves to a real, self-verifying
/// implementation. It is registered as a concrete singleton in
/// <c>AddOmegaSubsystems</c> — deliberately outside the
/// <see cref="IOmegaCapabilityService"/> enumerable so the capability count
/// stays at twenty — while still honouring the capability contract
/// (<see cref="OmegaCapabilityDescriptor"/> + deterministic probe) so it can
/// be probed wherever it is consumed.
/// </remarks>
public sealed class DesiredStateEvaluator : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "desired-state-manifest", "DesiredStateManifest",
        "Desired State Manifest — versioned desired-state declarations, actual-state snapshots, divergence evaluation",
        [], new Dictionary<string, string>
        {
            ["dsm.v1"] = "divergence-report",
            ["manifest.v1"] = "content-hash",
        });

    /// <summary>
    /// Evaluate a manifest against a snapshot. Pure delegation to the
    /// comparator — deterministic, no I/O, no clock.
    /// </summary>
    public DivergenceReport Evaluate(
        DesiredStateManifest manifest,
        ActualStateSnapshot snapshot,
        bool strict = false) =>
        DesiredStateComparator.Compare(manifest, snapshot, strict);

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        // Deterministic self-verification corpus: one converged component, one
        // planted missing required component, one planted drifted component
        // (wrong image, below minimum ready replicas, missing required
        // metadata key), and one undeclared extra. The comparator must catch
        // all three failure shapes or the DSM cannot be trusted to detect
        // drift in production.
        var issued = new DateTimeOffset(2026, 1, 1, 0, 0, 0, TimeSpan.Zero);
        var manifest = new DesiredStateManifest(
            "dsm-probe", DesiredStateScope.Workload, "probe-workload", 1,
            issued, "omega-dsm-probe",
            [
                new DesiredComponent(
                    "converged-svc", DesiredComponentKind.Deployment, "korenet",
                    MinReplicas: 1, MaxReplicas: 3, Required: true,
                    new Dictionary<string, string> { ["label.app"] = "converged" }),
                new DesiredComponent(
                    "missing-svc", DesiredComponentKind.Deployment, "korenet",
                    MinReplicas: 1, MaxReplicas: 1, Required: true,
                    new Dictionary<string, string>()),
                new DesiredComponent(
                    "drifted-svc", DesiredComponentKind.Deployment, "korenet",
                    MinReplicas: 2, MaxReplicas: 4, Required: true,
                    new Dictionary<string, string> { ["label.tier"] = "backend" })
                {
                    ExpectedImage = "registry.korenet.cloud/drifted:1.0.0",
                },
            ]);

        var snapshot = new ActualStateSnapshot(
            "snap-probe", "probe-cluster", issued,
            [
                new ObservedComponent(
                    "converged-svc", DesiredComponentKind.Deployment, "korenet",
                    "registry.korenet.cloud/converged:1.0.0",
                    ReadyReplicas: 1, DesiredReplicas: 1, Present: true,
                    new Dictionary<string, string> { ["label.app"] = "converged" }),
                new ObservedComponent(
                    "drifted-svc", DesiredComponentKind.Deployment, "korenet",
                    "registry.korenet.cloud/drifted:2.0.0",
                    ReadyReplicas: 1, DesiredReplicas: 1, Present: true,
                    new Dictionary<string, string>()),
                new ObservedComponent(
                    "extra-svc", DesiredComponentKind.Deployment, "korenet",
                    "registry.korenet.cloud/extra:1.0.0",
                    ReadyReplicas: 1, DesiredReplicas: 1, Present: true,
                    new Dictionary<string, string>()),
            ],
            []);

        var report = Evaluate(manifest, snapshot);

        var drift = report.DriftedComponents.Count == 1
            ? report.DriftedComponents[0].Differences
            : (IReadOnlyList<string>)[];
        var operational = report.OverallStatus == ConvergenceStatus.Diverged
                          && report.MissingComponents.Count == 1
                          && report.MissingComponents[0].Desired.Name == "missing-svc"
                          && report.DriftedComponents.Count == 1
                          && report.DriftedComponents[0].Desired.Name == "drifted-svc"
                          && drift.Any(d => d.StartsWith("image:", StringComparison.Ordinal))
                          && drift.Any(d => d.Contains("below minimum", StringComparison.Ordinal))
                          && drift.Any(d => d.StartsWith("missing metadata key", StringComparison.Ordinal))
                          && report.ExtraComponents.Count == 1
                          && report.ExtraComponents[0].Observed.Name == "extra-svc";

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string>
            {
                $"self-verification failed: status={report.OverallStatus} " +
                $"missing={report.MissingComponents.Count} drifted={report.DriftedComponents.Count} " +
                $"extras={report.ExtraComponents.Count}",
            };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["manifestHash"] = manifest.ComputeContentHash(),
                ["status"] = report.OverallStatus.ToString(),
                ["missing"] = report.MissingComponents.Count.ToString(),
                ["drifted"] = report.DriftedComponents.Count.ToString(),
                ["extras"] = report.ExtraComponents.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(
                ((IReadOnlyList<string>)[manifest.ComputeContentHash(), report.OverallStatus.ToString()])
                .Concat(report.MissingComponents.Select(m => $"missing:{m.Desired.Name}"))
                .Concat(report.DriftedComponents.Select(d =>
                    $"drifted:{d.Desired.Name}:{string.Join(",", d.Differences)}")))));
    }
}
