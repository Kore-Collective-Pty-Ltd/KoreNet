namespace KoreNet.Ksscp.Policy;

/// <summary>
/// Spec §17 — the safeguard principles a policy is evaluated against. A safeguard and
/// evidence layer — never a pretext to override lawful institutions.
/// </summary>
public enum PeopleInterestPrinciple
{
    Transparency,
    Accountability,
    NonDiscrimination,
    DataProtection,
    Accessibility,
    ConsumerProtection,
    FinancialInclusion,
    Auditability,
    DisputeHandling,
    ProtectionFromUnauthorisedFinancialAction
}

/// <summary>How a policy measures against each safeguard principle.</summary>
public sealed record PeopleInterestContext
{
    /// <summary>Principles the policy demonstrably satisfies.</summary>
    public IReadOnlySet<PeopleInterestPrinciple> Satisfied { get; init; } =
        new HashSet<PeopleInterestPrinciple>();

    /// <summary>Principles the policy demonstrably violates.</summary>
    public IReadOnlySet<PeopleInterestPrinciple> Violated { get; init; } =
        new HashSet<PeopleInterestPrinciple>();

    /// <summary>Principles with no evidence either way — surfaced, never assumed.</summary>
    public IReadOnlySet<PeopleInterestPrinciple> Unknown =>
        Enum.GetValues<PeopleInterestPrinciple>()
            .Where(p => !Satisfied.Contains(p) && !Violated.Contains(p))
            .ToHashSet();
}

public sealed record PeopleInterestAssessment
{
    public required bool Passed { get; init; }
    public required IReadOnlyList<PeopleInterestPrinciple> Violated { get; init; }
    public required IReadOnlyList<PeopleInterestPrinciple> Unevidenced { get; init; }
}

public interface IPeopleInterestSafeguard
{
    /// <summary>
    /// Fails only on demonstrated violations. Unevidenced principles are reported in
    /// the assessment — they do not silently pass.
    /// </summary>
    PeopleInterestAssessment Evaluate(PeopleInterestContext context);
}

public sealed class PeopleInterestSafeguard : IPeopleInterestSafeguard
{
    public PeopleInterestAssessment Evaluate(PeopleInterestContext context)
    {
        var violated = context.Violated.OrderBy(p => p).ToArray();
        var unevidenced = context.Unknown.OrderBy(p => p).ToArray();
        return new PeopleInterestAssessment
        {
            Passed = violated.Length == 0,
            Violated = violated,
            Unevidenced = unevidenced
        };
    }
}
