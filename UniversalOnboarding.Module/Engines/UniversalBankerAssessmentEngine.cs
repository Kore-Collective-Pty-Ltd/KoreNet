namespace UniversalOnboarding.Module.Engines;

public sealed record BankerAssessmentPolicy(string Designation,
    IReadOnlyDictionary<string, int> MinimumScores, IReadOnlyList<string> PracticalChecks,
    IReadOnlyList<string> RequiredReviewRoles, int RecertificationMonths);

public sealed record BankerAssessmentReview(string Role, string ReviewerKoreId, bool Approved, string EvidenceRef);
public sealed record BankerAssessmentResult(bool EligibleForAward, IReadOnlyList<string> Failures);

public sealed class UniversalBankerAssessmentEngine
{
    public static readonly IReadOnlySet<string> AutomaticFailures = new HashSet<string>(StringComparer.Ordinal)
    {
        "fabricated-confirmation", "inferred-settlement-as-confirmed", "approval-bypass", "sod-violation",
        "compliance-disabled", "unauthorized-ledger-manipulation", "intentional-duplicate-payment",
        "credential-misuse", "evidence-destruction", "hidden-intervention", "false-bank-authority"
    };

    public static BankerAssessmentPolicy DefaultPolicy(string designation)
    {
        if (designation is not ("KCUB" or "IKUB" or "KCUB-TL"))
            throw new ArgumentException("Unknown designation.", nameof(designation));
        var scores = new Dictionary<string, int>(StringComparer.Ordinal)
        {
            ["Theory"] = 80, ["Technical"] = 80, ["Bank Operations"] = 80, ["Treasury"] = 80,
            ["Universal Settlement"] = 85, ["Reconciliation"] = 85, ["Transaction Forensics"] = 85, ["Capstone"] = 85
        };
        if (designation is "IKUB" or "KCUB-TL") scores["Advanced Simulation"] = 90;
        if (designation == "KCUB-TL") scores["Tiger Team Lead"] = 90;
        return new BankerAssessmentPolicy(designation, scores,
            designation == "KCUB" ? ["Practical", "Incident Simulation"] : ["Practical", "Incident Simulation", "Blind Chaos"],
            designation == "KCUB-TL" ? ["Senior Assessor", "Peer", "Command"] : ["Senior Assessor", "Peer"],
            designation == "KCUB" ? 24 : 12);
    }

    public BankerAssessmentResult Evaluate(BankerAssessmentPolicy policy, string candidateKoreId,
        IReadOnlyDictionary<string, int> scores, IReadOnlyDictionary<string, bool> practicalChecks,
        IReadOnlyList<BankerAssessmentReview> reviews, IReadOnlyList<string> integrityViolations)
    {
        var failures = new List<string>();
        if (policy.Designation is not ("KCUB" or "IKUB" or "KCUB-TL") || string.IsNullOrWhiteSpace(candidateKoreId) ||
            policy.MinimumScores.Count == 0 || policy.PracticalChecks.Count == 0 ||
            policy.RequiredReviewRoles.Count < 2 || policy.RequiredReviewRoles.Distinct().Count() != policy.RequiredReviewRoles.Count ||
            policy.RecertificationMonths <= 0 || policy.MinimumScores.Any(score => score.Value is < 1 or > 100))
            failures.Add("INVALID_ASSESSMENT_POLICY");
        foreach (var violation in integrityViolations)
            failures.Add(AutomaticFailures.Contains(violation) ? $"AUTOMATIC_FAILURE:{violation}" : $"UNRESOLVED_INTEGRITY_FINDING:{violation}");
        foreach (var requirement in policy.MinimumScores)
            if (!scores.TryGetValue(requirement.Key, out var score) || score < requirement.Value || score > 100)
                failures.Add($"SCORE_REQUIRED:{requirement.Key}");
        foreach (var requirement in policy.PracticalChecks)
            if (!practicalChecks.TryGetValue(requirement, out var passed) || !passed)
                failures.Add($"PRACTICAL_REQUIRED:{requirement}");
        var reviewers = new HashSet<string>(StringComparer.Ordinal);
        foreach (var role in policy.RequiredReviewRoles)
        {
            var matching = reviews.Where(review => review.Role == role).ToArray();
            if (matching.Length != 1 || !matching[0].Approved ||
                string.IsNullOrWhiteSpace(matching[0].ReviewerKoreId) || matching[0].ReviewerKoreId == candidateKoreId ||
                string.IsNullOrWhiteSpace(matching[0].EvidenceRef) || !reviewers.Add(matching[0].ReviewerKoreId))
                failures.Add($"INDEPENDENT_REVIEW_REQUIRED:{role}");
        }
        if (policy.Designation is "IKUB" or "KCUB-TL")
        {
            if (!policy.PracticalChecks.Contains("Blind Chaos")) failures.Add("BLIND_CHAOS_REQUIRED");
            if (!policy.MinimumScores.ContainsKey("Advanced Simulation")) failures.Add("ADVANCED_SIMULATION_REQUIRED");
        }
        if (policy.Designation == "KCUB-TL" && !policy.RequiredReviewRoles.Contains("Command"))
            failures.Add("COMMAND_REVIEW_REQUIRED");
        return new BankerAssessmentResult(failures.Count == 0, failures);
    }
}