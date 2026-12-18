namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω19 OmegaFull — universal completeness verification.
/// </summary>
/// <remarks>
/// Evaluates a requirement register against presented evidence. A requirement
/// is VERIFIED_COMPLETE only when every required evidence kind is present and
/// every dependency is itself VERIFIED_COMPLETE. Service health and successful
/// compilation are never treated as evidence — a requirement carrying only
/// those markers reports PARTIAL at best (directive §8, §44.25).
/// </remarks>
public sealed class OmegaFullService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-19", "OmegaFull",
        "Universal completeness verification — evidence-backed requirement evaluation",
        ["capability-registry", "certification-store"], new Dictionary<string, string>
        {
            ["requirements.v1"] = "requirement-register",
            ["completeness-verdict.v1"] = "completeness-verdict",
        });

    /// <summary>§45 classification set — deliberately the same vocabulary the audit reports.</summary>
    public enum Verdict { VerifiedComplete, Partial, Blocked, Failed, NotImplemented }

    /// <summary>
    /// Evidence kinds that are required to carry any completion claim.
    /// "health" and "compile" may appear in <see cref="OmegaRequirement.PresentedEvidence"/>
    /// but are ignored for verdict purposes.
    /// </summary>
    public static readonly IReadOnlySet<string> NonFunctionalEvidence =
        new HashSet<string>(StringComparer.Ordinal) { "health", "compile", "deployed" };

    public sealed record OmegaRequirement(
        string RequirementId,
        IReadOnlyList<string> RequiredEvidence,
        IReadOnlyList<string> PresentedEvidence,
        IReadOnlyList<string> Dependencies,
        IReadOnlyList<string> OpenBlockers,
        IReadOnlyList<string> FailedChecks);

    public sealed record RequirementVerdict(
        string RequirementId,
        Verdict Verdict,
        IReadOnlyList<string> MissingEvidence,
        IReadOnlyList<string> IncompleteDependencies);

    public sealed record CompletenessReport(
        IReadOnlyList<RequirementVerdict> Verdicts,
        int VerifiedCompleteCount,
        bool FullyComplete);

    public CompletenessReport Evaluate(IReadOnlyList<OmegaRequirement> requirements)
    {
        var verdicts = new Dictionary<string, RequirementVerdict>(StringComparer.Ordinal);
        var byId = requirements.ToDictionary(r => r.RequirementId, StringComparer.Ordinal);

        // Fixed-point pass: a requirement's verdict can only improve once its
        // dependencies are resolved. Requirements form a DAG; iterate to a
        // stable state, at most N rounds.
        for (var round = 0; round < requirements.Count; round++)
        {
            var changed = false;
            foreach (var req in requirements)
            {
                var verdict = EvaluateOne(req, byId, verdicts);
                if (!verdicts.TryGetValue(req.RequirementId, out var existing) || existing.Verdict != verdict.Verdict)
                {
                    verdicts[req.RequirementId] = verdict;
                    changed = true;
                }
            }
            if (!changed) break;
        }

        var ordered = requirements.Select(r => verdicts[r.RequirementId]).ToList();
        var complete = ordered.Count(v => v.Verdict == Verdict.VerifiedComplete);
        return new CompletenessReport(ordered, complete, complete == ordered.Count && ordered.Count > 0);
    }

    private static RequirementVerdict EvaluateOne(
        OmegaRequirement req,
        IReadOnlyDictionary<string, OmegaRequirement> byId,
        IReadOnlyDictionary<string, RequirementVerdict> verdicts)
    {
        var functional = req.PresentedEvidence.Where(e => !NonFunctionalEvidence.Contains(e)).ToHashSet(StringComparer.Ordinal);
        var missing = req.RequiredEvidence.Where(e => !functional.Contains(e)).ToList();
        if (req.RequiredEvidence.Count == 0)
            missing.Add("required-evidence-criteria");
        var incompleteDeps = req.Dependencies
            .Where(d => !byId.ContainsKey(d)
                        || !verdicts.TryGetValue(d, out var dv)
                        || dv.Verdict != Verdict.VerifiedComplete)
            .ToList();

        Verdict verdict;
        if (req.FailedChecks.Count > 0)
        {
            verdict = Verdict.Failed;
        }
        else if (req.OpenBlockers.Count > 0)
        {
            verdict = Verdict.Blocked;
        }
        else if (functional.Count == 0)
        {
            verdict = Verdict.NotImplemented;
        }
        else if (missing.Count > 0 || incompleteDeps.Count > 0)
        {
            verdict = Verdict.Partial;
        }
        else
        {
            verdict = Verdict.VerifiedComplete;
        }

        return new RequirementVerdict(req.RequirementId, verdict, missing, incompleteDeps);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var report = Evaluate(
        [
            // R1: fully evidenced, no deps -> VERIFIED_COMPLETE
            new("R1", ["implementation", "test"], ["implementation", "test", "health"], [], [], []),
            // R2: implementation only, test missing -> PARTIAL
            new("R2", ["implementation", "test"], ["implementation", "compile"], [], [], []),
            // R3: only health/compile markers -> NOT_IMPLEMENTED (health is not evidence)
            new("R3", ["implementation"], ["health", "compile"], [], [], []),
            // R4: open blocker -> BLOCKED despite full evidence
            new("R4", ["implementation", "test"], ["implementation", "test"], [], ["external-bank-connectivity"], []),
            // R5: failed check -> FAILED
            new("R5", ["implementation"], ["implementation"], [], [], ["recon-mismatch"]),
            // R6: depends on R2 which is PARTIAL -> PARTIAL despite own evidence
            new("R6", ["implementation"], ["implementation"], ["R2"], [], []),
        ]);

        var operational = report.Verdicts.Count == 6
                          && report.Verdicts[0].Verdict == Verdict.VerifiedComplete
                          && report.Verdicts[1].Verdict == Verdict.Partial
                          && report.Verdicts[2].Verdict == Verdict.NotImplemented
                          && report.Verdicts[3].Verdict == Verdict.Blocked
                          && report.Verdicts[4].Verdict == Verdict.Failed
                          && report.Verdicts[5].Verdict == Verdict.Partial
                          && !report.FullyComplete;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { $"self-verification failed: {report.VerifiedCompleteCount}/{report.Verdicts.Count} complete" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["verified_complete"] = report.VerifiedCompleteCount.ToString(),
                ["requirements"] = report.Verdicts.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(report.Verdicts.Select(v => $"{v.RequirementId}:{v.Verdict}"))));
    }
}
