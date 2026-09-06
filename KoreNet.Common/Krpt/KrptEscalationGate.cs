namespace KoreNet.Common.Krpt;

public sealed record KrptEscalationDecision
{
    /// <summary>Whether the escalation proceeds. True does not mean a rule sanctioned it.</summary>
    public required bool Allowed { get; init; }

    /// <summary>A rule matched. This is the only reason to proceed that is a positive result.</summary>
    public required bool Sanctioned { get; init; }

    /// <summary>Proceeding only because no rules were loaded. A misconfiguration, not a pass.</summary>
    public bool NoRulesLoaded { get; init; }

    /// <summary>Proceeding only because enforcement is off. Would have been blocked.</summary>
    public bool ObservedOnly { get; init; }

    public string? Reason { get; init; }
}

/// <summary>
/// Decides whether config/krpt/triggers.yaml sanctions escalating a case right now.
///
/// This lives here rather than in the worker so it can be tested without standing up a host.
/// The distinction that matters is between the three ways an escalation can proceed: because a
/// rule allowed it, because enforcement is off, or because no rules loaded at all. Collapsing
/// those into one boolean is how a misconfiguration reads as approval.
/// </summary>
public static class KrptEscalationGate
{
    public const string TierZeroEvent = "TIMER.SLA_BREACH";
    public const string SilenceEvent = "TIMER.NO_RESPONSE";

    /// <summary>
    /// Tier 0 is waiting on its own SLA; every tier above it is escalating because nobody
    /// answered.
    /// </summary>
    public static string EventForTier(int currentTier) =>
        currentTier == 0 ? TierZeroEvent : SilenceEvent;

    public static KrptEscalationDecision Decide(
        KrptTriggerEvaluator? evaluator,
        int currentTier,
        bool enforce)
    {
        // No rules is a misconfiguration, and it still proceeds: escalation is how an
        // unacknowledged payment gets chased, so losing the rule file must not silently stop
        // that. It is reported as unsanctioned so the caller can say so.
        if (evaluator is null || evaluator.Rules.Count == 0)
        {
            return new KrptEscalationDecision
            {
                Allowed = true,
                Sanctioned = false,
                NoRulesLoaded = true,
                Reason = "No KRPT trigger rules are loaded.",
            };
        }

        var result = evaluator.Evaluate(
            EventForTier(currentTier),
            new Dictionary<string, string?> { ["current_tier"] = currentTier.ToString() });

        if (result.Matched)
        {
            return new KrptEscalationDecision { Allowed = true, Sanctioned = true };
        }

        var reason = result.Error ?? result.UnmetConstraint ?? "no rule matched";

        return new KrptEscalationDecision
        {
            Allowed = !enforce,
            Sanctioned = false,
            ObservedOnly = !enforce,
            Reason = reason,
        };
    }
}
