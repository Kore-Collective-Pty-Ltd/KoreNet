using System.Globalization;

namespace KoreNet.Common.Krpt;

public sealed record KrptEscalationRule
{
    public required string Event { get; init; }
    public required string Action { get; init; }
    public int? TargetTier { get; init; }
    public string Description { get; init; } = string.Empty;
    public IReadOnlyList<string> Constraints { get; init; } = [];
}

public sealed record KrptEvaluationResult
{
    public required bool Matched { get; init; }
    public KrptEscalationRule? Rule { get; init; }

    /// <summary>Which constraint stopped the match. Populated on the near-miss, for diagnosis.</summary>
    public string? UnmetConstraint { get; init; }

    /// <summary>Set when a constraint could not be understood. Never treated as satisfied.</summary>
    public string? Error { get; init; }

    public static KrptEvaluationResult NoMatch(string? unmet = null, string? error = null) =>
        new() { Matched = false, UnmetConstraint = unmet, Error = error };

    public static KrptEvaluationResult Match(KrptEscalationRule rule) =>
        new() { Matched = true, Rule = rule };
}

/// <summary>
/// Decides which escalation rule an event satisfies. It decides only - executing the action is
/// the caller's job, and the terminal one stays behind the human gate it declares.
///
/// The constraint language is exactly what config/krpt/triggers.yaml uses: equality, greater-than,
/// an existence check, and OR. Anything else is refused rather than guessed at, because a
/// constraint nobody can parse must never read as satisfied.
/// </summary>
public sealed class KrptTriggerEvaluator(IReadOnlyList<KrptEscalationRule> rules)
{
    public IReadOnlyList<KrptEscalationRule> Rules { get; } = rules;

    /// <summary>
    /// Rules are ordered, and the first fully satisfied one wins. A near-miss is reported so an
    /// operator can see which condition held the escalation back.
    /// </summary>
    public KrptEvaluationResult Evaluate(string eventName, IReadOnlyDictionary<string, string?> context)
    {
        if (string.IsNullOrWhiteSpace(eventName))
        {
            return KrptEvaluationResult.NoMatch(error: "Event name was empty.");
        }

        KrptEvaluationResult? nearMiss = null;

        foreach (var rule in Rules.Where(r =>
                     string.Equals(r.Event, eventName, StringComparison.OrdinalIgnoreCase)))
        {
            var unmet = FirstUnsatisfied(rule, context, out var error);

            if (error is not null)
            {
                return KrptEvaluationResult.NoMatch(error: error);
            }

            if (unmet is null)
            {
                return KrptEvaluationResult.Match(rule);
            }

            nearMiss ??= KrptEvaluationResult.NoMatch(unmet);
        }

        return nearMiss ?? KrptEvaluationResult.NoMatch();
    }

    private static string? FirstUnsatisfied(
        KrptEscalationRule rule, IReadOnlyDictionary<string, string?> context, out string? error)
    {
        error = null;

        foreach (var constraint in rule.Constraints)
        {
            bool satisfied;

            try
            {
                satisfied = EvaluateDisjunction(constraint, context);
            }
            catch (FormatException ex)
            {
                error = $"Rule '{rule.Event} -> {rule.Action}' has an unparseable constraint: {ex.Message}";
                return constraint;
            }

            if (!satisfied)
            {
                return constraint;
            }
        }

        return null;
    }

    private static bool EvaluateDisjunction(string constraint, IReadOnlyDictionary<string, string?> context)
        => constraint.Split("||", StringSplitOptions.RemoveEmptyEntries)
            .Any(term => EvaluateTerm(term.Trim(), context));

    private static bool EvaluateTerm(string term, IReadOnlyDictionary<string, string?> context)
    {
        if (term.EndsWith(" exists", StringComparison.OrdinalIgnoreCase))
        {
            var field = term[..^" exists".Length].Trim();
            return context.TryGetValue(field, out var present) && !string.IsNullOrWhiteSpace(present);
        }

        var equality = term.Split("==", 2, StringSplitOptions.None);
        if (equality.Length == 2)
        {
            var field = equality[0].Trim();
            var expected = equality[1].Trim().Trim('"', '\'');

            // An absent field is not a match. Treating "unknown" as "equal" is how an
            // unpopulated context satisfies a control it was never checked against.
            return context.TryGetValue(field, out var actual)
                   && actual is not null
                   && string.Equals(actual.Trim(), expected, StringComparison.OrdinalIgnoreCase);
        }

        var greater = term.Split('>', 2, StringSplitOptions.None);
        if (greater.Length == 2 && !term.Contains(">=", StringComparison.Ordinal))
        {
            var field = greater[0].Trim();
            var boundText = greater[1].Trim();

            if (!decimal.TryParse(boundText, NumberStyles.Any, CultureInfo.InvariantCulture, out var bound))
            {
                throw new FormatException($"'{boundText}' is not a number in '{term}'.");
            }

            return context.TryGetValue(field, out var raw)
                   && decimal.TryParse(raw, NumberStyles.Any, CultureInfo.InvariantCulture, out var value)
                   && value > bound;
        }

        throw new FormatException($"Unsupported constraint '{term}'.");
    }
}
