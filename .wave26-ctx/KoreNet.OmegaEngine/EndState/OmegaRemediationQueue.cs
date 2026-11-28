namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// §6 remediation queue entry — one deficient component, its measured state,
/// what is missing, what was discovered that might satisfy it, and the next
/// concrete actions. The queue never invents repair steps: actions derive
/// deterministically from the unmet criteria.
/// </summary>
public sealed record OmegaRemediationItem(
    string CatalogueId,
    string Name,
    OmegaTier Tier,
    OmegaEndState State,
    OmegaEndState InternalAttainment,
    IReadOnlyList<string> UnmetCriteria,
    IReadOnlyList<string> ExternalBlockers,
    IReadOnlyList<string> DiscoveredImplementations,
    IReadOnlyList<string> SuggestedActions,
    OmegaRemediationAction? LastAction = null,
    int FailedActionCount = 0);

/// <summary>
/// Projects the convergence report onto the remediation work list. Ordering is
/// deliberate: live failures first, compliance findings next, then the
/// least-complete entries — the queue always confronts the worst truth first.
/// Certified entries leave the queue entirely.
/// </summary>
public static class OmegaRemediationQueue
{
    private static readonly IReadOnlyDictionary<string, string> Actions =
        new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["implementation"] = "implement the component — no certifiable implementation is registered",
            ["implementation_complete"] = "complete the partial implementation and prove coverage",
            ["functionality_implemented"] = "prove the self-verification probe executes",
            ["dependencies_satisfied"] = "satisfy declared upstream dependencies",
            ["apis_functional"] = "verify API health end to end",
            ["events_propagate"] = "verify event publication, routing and delivery",
            ["workflows_execute"] = "prove workflow execution against live services",
            ["permissions_enforced"] = "verify server-side authorization enforcement",
            ["deployment_confirmed"] = "deploy and confirm rollout through release procedure",
            ["monitoring_operational"] = "wire monitoring and telemetry to green-on-evidence",
            ["human_administration_works"] = "verify the human administration surface",
            ["audit_evidence_present"] = "produce audit evidence for the capability",
            ["recovery_verified"] = "test the recovery procedure end to end",
            ["mqsga_requirements_satisfied"] = "run the MQSGA gate audit to closure",
        };

    public static IReadOnlyList<OmegaRemediationItem> Build(
        OmegaConvergenceReport report,
        IReadOnlyList<OmegaCatalogueEntry> catalogue,
        IReadOnlyDictionary<string, IReadOnlyList<OmegaRemediationAction>>? history = null)
    {
        var byId = catalogue.ToDictionary(e => e.CatalogueId, StringComparer.Ordinal);

        return report.Entries
            .Where(r => r.State != OmegaEndState.Certified)
            .OrderBy(r => Rank(r.State))
            .ThenBy(r => r.InternalAttainment)
            .ThenBy(r => r.CatalogueId, StringComparer.Ordinal)
            .Select(r =>
            {
                byId.TryGetValue(r.CatalogueId, out var entry);
                var actions = new List<string>();
                if (r.State == OmegaEndState.Failed)
                    actions.Add("investigate root cause before redeploying — do not repeat the failed repair");
                if (r.State == OmegaEndState.Noncompliant)
                    actions.Add("resolve compliance findings before further progression");
                if (r.State == OmegaEndState.ExternalDependencyBlocked)
                    actions.Add("escalate external dependency; internal attainment is " + r.InternalAttainment);
                if (entry?.DiscoveredImplementations.Count > 0)
                    actions.Add("reconcile discovered candidates: " + string.Join(", ", entry.DiscoveredImplementations));
                actions.AddRange(r.UnmetCriteria.Select(c =>
                    Actions.TryGetValue(c, out var a) ? a : $"satisfy criterion '{c}'"));
                if (r.State == OmegaEndState.Discovered)
                    actions.Add("assess the component — nothing has been measured");

                var attempts = history?.GetValueOrDefault(r.CatalogueId) ?? [];
                var failedCount = attempts.Count(a => a.Outcome == "failed");
                var last = attempts.Count > 0 ? attempts[^1] : null;
                // §6: the same unsuccessful repair must not silently repeat —
                // two or more failures demand root-cause investigation first.
                if (failedCount >= 2)
                    actions.Insert(0, $"REPEATED FAILURES ({failedCount}) — root-cause investigation required before any further repair attempt");
                else if (last?.Outcome == "failed")
                    actions.Insert(0, "last action failed — investigate before retrying");

                return new OmegaRemediationItem(
                    r.CatalogueId, r.Name, r.Tier, r.State, r.InternalAttainment,
                    r.UnmetCriteria, r.ExternalBlockers,
                    entry?.DiscoveredImplementations ?? (IReadOnlyList<string>)[],
                    actions, last, failedCount);
            })
            .ToList();
    }

    private static int Rank(OmegaEndState state) => state switch
    {
        OmegaEndState.Failed => 0,
        OmegaEndState.Noncompliant => 1,
        OmegaEndState.ExternalDependencyBlocked => 2,
        _ => 3,
    };
}
