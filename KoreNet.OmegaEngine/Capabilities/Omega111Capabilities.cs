namespace KoreNet.OmegaEngine.Capabilities;

public sealed record OmegaTotalityIssue(string Code, string CapabilityId);

public sealed record OmegaTotalityAssessment(
    int ExpectedCount,
    int ReceivedCount,
    IReadOnlyList<OmegaTotalityIssue> Issues)
{
    public bool Complete => ExpectedCount > 0 && ReceivedCount == ExpectedCount && Issues.Count == 0;
}

/// <summary>Assesses probe completeness; it does not attest production health.</summary>
public sealed class OmegaSupremeTotalityService : IOmegaAggregateCapability
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-SUPREME-TOTALITY", "OmegaSupremeTotality",
        "Evidence completeness and probe outcome assessment",
        ["OMEGA-13"], new Dictionary<string, string> { ["totality.v1"] = "probe-assessment" });

    public OmegaTotalityAssessment Assess(
        IReadOnlyCollection<string> expectedIds,
        IReadOnlyCollection<OmegaCapabilityProbe> probes)
    {
        ArgumentNullException.ThrowIfNull(expectedIds);
        ArgumentNullException.ThrowIfNull(probes);

        var issues = new List<OmegaTotalityIssue>();
        var expected = new HashSet<string>(StringComparer.Ordinal);
        foreach (var id in expectedIds)
        {
            if (string.IsNullOrWhiteSpace(id))
                throw new ArgumentException("Expected capability IDs must not be blank.", nameof(expectedIds));
            if (!expected.Add(id))
                throw new ArgumentException($"Duplicate expected capability ID: {id}", nameof(expectedIds));
        }

        if (expected.Count == 0)
            issues.Add(new("EMPTY_SCOPE", ""));

        var received = new HashSet<string>(StringComparer.Ordinal);
        foreach (var probe in probes)
        {
            if (probe is null || string.IsNullOrWhiteSpace(probe.CapabilityId))
            {
                issues.Add(new("INVALID_PROBE", ""));
                continue;
            }

            var id = probe.CapabilityId;
            if (!received.Add(id))
                issues.Add(new("DUPLICATE_PROBE", id));
            if (!expected.Contains(id))
                issues.Add(new("UNEXPECTED_PROBE", id));
            if (!OmegaProbeDigest.IsSha256Hex(probe.EvidenceDigest))
                issues.Add(new("INVALID_DIGEST", id));
            if (!probe.Operational)
                issues.Add(new("NON_OPERATIONAL", id));
            if (probe.Findings is null || probe.Findings.Count > 0)
                issues.Add(new("PROBE_FINDINGS", id));
        }

        foreach (var id in expected.Except(received, StringComparer.Ordinal))
            issues.Add(new("MISSING_PROBE", id));

        return new(expected.Count, received.Count,
            issues.OrderBy(i => i.Code, StringComparer.Ordinal)
                .ThenBy(i => i.CapabilityId, StringComparer.Ordinal).ToArray());
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var sample = Omega111Probe.Sample();
        var complete = Assess(["sample"], [sample]).Complete;
        var missing = Assess(["sample"], []).Complete;
        return Task.FromResult(Omega111Probe.Result(Descriptor.CapabilityId, complete && !missing));
    }
}

/// <summary>Runs a read-only sweep over leaf probes, with at most five in flight.</summary>
public sealed class Omega111Service : IOmegaAggregateCapability
{
    public const int MaximumParallelProbes = 5;

    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-111", "Omega111", "Bounded, read-only capability probe sweep",
        ["OMEGA-SUPREME-TOTALITY"],
        new Dictionary<string, string> { ["omega111.v1"] = "bounded-probe-sweep" });

    public async Task<OmegaTotalityAssessment> SweepAsync(
        IEnumerable<IOmegaCapabilityService> capabilities,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(capabilities);
        cancellationToken.ThrowIfCancellationRequested();
        var leaves = capabilities.Where(c => c is not IOmegaAggregateCapability)
            .OrderBy(c => c.Descriptor.CapabilityId, StringComparer.Ordinal).ToArray();
        var ids = leaves.Select(c => c.Descriptor.CapabilityId).ToArray();
        if (ids.Any(string.IsNullOrWhiteSpace) || ids.Distinct(StringComparer.Ordinal).Count() != ids.Length)
            throw new ArgumentException("Capability IDs must be nonblank and unique.", nameof(capabilities));

        using var semaphore = new SemaphoreSlim(MaximumParallelProbes);
        var results = await Task.WhenAll(leaves.Select(RunOneAsync));
        return new OmegaSupremeTotalityService().Assess(ids, results);

        async Task<OmegaCapabilityProbe> RunOneAsync(IOmegaCapabilityService capability)
        {
            await semaphore.WaitAsync(cancellationToken);
            try
            {
                var result = await OmegaProbeRunner.RunAllAsync([capability], cancellationToken);
                return result[0];
            }
            finally
            {
                semaphore.Release();
            }
        }
    }

    public async Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default)
    {
        var assessment = await SweepAsync([new Omega111Probe.SampleCapability()], cancellationToken);
        return Omega111Probe.Result(Descriptor.CapabilityId, assessment.Complete);
    }
}

public sealed record OmegaSentinelFinding(string Code, string CapabilityId, string Severity);

/// <summary>Projects assessment issues to findings, without taking automated action.</summary>
public sealed class Omega111SentinelSupremeService : IOmegaAggregateCapability
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-111-SENTINEL-SUPREME", "Omega111SentinelSupreme",
        "Read-only Sentinel findings for Omega111 evidence gaps",
        ["OMEGA-111", "OMEGA-26"],
        new Dictionary<string, string> { ["omega111-sentinel.v1"] = "assessment-findings" });

    public IReadOnlyList<OmegaSentinelFinding> Find(OmegaTotalityAssessment assessment)
    {
        ArgumentNullException.ThrowIfNull(assessment);
        if (!assessment.Complete && assessment.Issues.Count == 0)
            return [new OmegaSentinelFinding("INCOMPLETE_ASSESSMENT", "", "HIGH")];
        return assessment.Issues.Select(issue =>
            new OmegaSentinelFinding(issue.Code, issue.CapabilityId, "HIGH")).ToArray();
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var assessment = new OmegaSupremeTotalityService().Assess(["sample"], []);
        var findings = Find(assessment);
        return Task.FromResult(Omega111Probe.Result(Descriptor.CapabilityId,
            findings.Count == 1 && findings[0].Code == "MISSING_PROBE"));
    }
}

internal static class Omega111Probe
{
    public static OmegaCapabilityProbe Sample() =>
        new("sample", true, new Dictionary<string, string>(), [], OmegaProbeDigest.Of(["sample"]));

    public static OmegaCapabilityProbe Result(string id, bool passed)
    {
        var findings = passed ? Array.Empty<string>() : ["self-verification failed"];
        return new(id, passed, new Dictionary<string, string>(), findings,
            OmegaProbeDigest.Of([id, passed.ToString()]));
    }

    internal sealed class SampleCapability : IOmegaCapabilityService
    {
        public OmegaCapabilityDescriptor Descriptor { get; } = new(
            "sample", "sample", "self-verification", [], new Dictionary<string, string>());
        public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(Sample());
        }
    }
}
