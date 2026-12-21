namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω05 Omega777 — multidimensional financial orchestration.
/// </summary>
/// <remarks>
/// Produces the orchestration plan the directive's operating principle
/// requires: OBSERVE → AUTHENTICATE → VERIFY → RECONCILE → RESOLVE → CASCADE →
/// HARMONISE → SEAL → ANCHOR → ASSURE → OPTIMISE. A plan step becomes eligible
/// only when its upstream requirements are met — e.g. ANCHOR is planned only
/// for records that reached settlement-final truth, and SEAL only once the
/// alignment vector is complete. The capability plans; execution of the
/// financial steps themselves remains gated elsewhere.
/// </remarks>
public sealed class Omega777Service : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-05", "Omega777",
        "Multidimensional financial orchestration — unified orchestration planning",
        ["truth-mesh", "cascade-engine", "harmonic-seal", "genesis-block-07"], new Dictionary<string, string>
        {
            ["orchestration.v1"] = "orchestration-plan",
        });

    /// <summary>The directive's universal operating principle, in order.</summary>
    public static readonly IReadOnlyList<string> OperatingPrinciple =
    [
        "OBSERVE", "AUTHENTICATE", "VERIFY", "RECONCILE", "RESOLVE",
        "CASCADE", "HARMONISE", "SEAL", "ANCHOR", "ASSURE", "OPTIMISE",
    ];

    public sealed record OrchestrationContext(
        string EventId,
        string TruthClass,           // asserted|observed|...|settlement_final|availability_confirmed
        bool AlignmentVectorComplete,
        bool SettlementEvidencePresent,
        bool AnchorAuthorityPresent);

    public sealed record PlanStep(string Stage, bool Eligible, string? BlockedBy);

    /// <summary>
    /// Builds the orchestration plan for an event. Steps are always emitted in
    /// principle order; each is marked eligible or carries its blocker — a
    /// step is never skipped silently and never eligible ahead of its
    /// prerequisites.
    /// </summary>
    public IReadOnlyList<PlanStep> Plan(OrchestrationContext ctx)
    {
        var truthRank = ctx.TruthClass switch
        {
            "asserted" => 0, "observed" => 1, "corroborated" => 2,
            "authoritative" => 3, "contested" => 3, "reconciled" => 4,
            "settlement_final" => 5, "availability_confirmed" => 6,
            _ => -1,
        };

        var steps = new List<PlanStep>();
        void Step(string stage, bool eligible, string? blockedBy = null) =>
            steps.Add(new PlanStep(stage, eligible, eligible ? null : blockedBy ?? "upstream prerequisite unmet"));

        Step("OBSERVE", truthRank >= 0);
        Step("AUTHENTICATE", truthRank >= 1, "no observation evidence");
        Step("VERIFY", truthRank >= 2, "not corroborated");
        Step("RECONCILE", truthRank >= 3, "not authoritative");
        Step("RESOLVE", truthRank >= 4, "unreconciled or contested");
        Step("CASCADE", truthRank >= 4, "nothing verified to propagate");
        Step("HARMONISE", truthRank >= 4 && ctx.AlignmentVectorComplete,
            truthRank < 4 ? "nothing verified to harmonise" : "alignment vector incomplete");
        Step("SEAL", ctx.AlignmentVectorComplete && truthRank >= 4, "requires aligned reconciled state");
        Step("ANCHOR", truthRank >= 5 && ctx.SettlementEvidencePresent && ctx.AnchorAuthorityPresent,
            truthRank < 5 ? "not settlement-final — ineligible for anchoring"
            : !ctx.SettlementEvidencePresent ? "no settlement evidence"
            : "no anchor authority");
        Step("ASSURE", steps.Any(s => s.Stage == "SEAL" && s.Eligible), "no seal to assure");
        Step("OPTIMISE", true); // optimisation is always admissible — it measures, it does not move funds

        return steps;
    }

    /// <summary>Stages that may run concurrently once their prerequisites hold.</summary>
    public IReadOnlyList<IReadOnlyList<string>> ParallelWaves(IReadOnlyList<PlanStep> plan)
    {
        // The principle is sequential by design; independent verifications
        // (AUTHENTICATE..RESOLVE chain) must stay ordered, but OPTIMISE is
        // always concurrent-safe and ASSURE may run alongside OPTIMISE.
        var eligible = plan.Where(p => p.Eligible).Select(p => p.Stage).ToHashSet(StringComparer.Ordinal);
        var waves = new List<List<string>>();
        foreach (var s in OperatingPrinciple.Where(eligible.Contains))
        {
            if (s == "OPTIMISE" && waves.Count > 0 && waves[^1].SequenceEqual(["ASSURE"]))
                waves[^1].Add(s);
            else
                waves.Add([s]);
        }
        return waves.Select(w => (IReadOnlyList<string>)w).ToList();
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var full = Plan(new OrchestrationContext(
            "e1", "settlement_final", AlignmentVectorComplete: true,
            SettlementEvidencePresent: true, AnchorAuthorityPresent: true));
        var early = Plan(new OrchestrationContext(
            "e2", "observed", AlignmentVectorComplete: false,
            SettlementEvidencePresent: false, AnchorAuthorityPresent: false));
        var contested = Plan(new OrchestrationContext(
            "e3", "contested", AlignmentVectorComplete: true,
            SettlementEvidencePresent: true, AnchorAuthorityPresent: true));

        var anchorStep = full.First(s => s.Stage == "ANCHOR");
        var earlyAnchor = early.First(s => s.Stage == "ANCHOR");
        var contestedResolve = contested.First(s => s.Stage == "RESOLVE");
        var contestedAnchor = contested.First(s => s.Stage == "ANCHOR");

        var operational = full.All(s => s.Eligible)
                          && anchorStep.Eligible
                          && !earlyAnchor.Eligible
                          && earlyAnchor.BlockedBy!.Contains("settlement-final")
                          && !contestedResolve.Eligible
                          && !contestedAnchor.Eligible
                          && early.Count(s => !s.Eligible) >= 6
                          && OperatingPrinciple.SequenceEqual(full.Select(s => s.Stage));

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed: orchestration plan did not honour prerequisites" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["full_eligible"] = full.Count(s => s.Eligible).ToString(),
                ["early_blocked"] = early.Count(s => !s.Eligible).ToString(),
            },
            findings,
            OmegaProbeDigest.Of(full.Select(s => $"{s.Stage}:{s.Eligible}")
                .Concat(early.Where(s => !s.Eligible).Select(s => $"{s.Stage}:{s.BlockedBy}")))));
    }
}
