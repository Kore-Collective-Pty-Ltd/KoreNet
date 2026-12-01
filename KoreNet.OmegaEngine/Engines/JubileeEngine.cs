namespace KoreNet.OmegaEngine.Engines;

/// <summary>
/// Jubilee Engine — legal-authority-gated settlement-relief eligibility.
/// </summary>
/// <remarks>
/// A jubilee action discharges or restructures obligations — that is a legal
/// act, not a computation. The engine therefore computes *eligibility sets*
/// only: which obligations satisfy the stated relief criteria. Every output
/// carries RequiresLegalApproval=true and the engine refuses to produce an
/// eligibility set without a recorded legal-authority grant — it fails closed
/// rather than implying authority it does not have.
/// </remarks>
public sealed class JubileeEngine
{
    public sealed record Obligation(
        string ObligationId, string DebtorId, decimal Principal,
        string Currency, DateTimeOffset OriginatedAt, string Status);

    public sealed record EligibilityDecision(
        string ObligationId, bool Eligible, string Reason);

    public sealed record EligibilitySet(
        string LegalAuthorityRef,
        IReadOnlyList<EligibilityDecision> Decisions,
        bool RequiresLegalApproval);

    /// <summary>
    /// Compute eligibility under a relief criterion. Throws when the legal
    /// authority reference is absent — no authority, no set.
    /// </summary>
    public EligibilitySet Assess(
        IReadOnlyList<Obligation> obligations,
        Func<Obligation, bool> reliefCriterion,
        string reliefRationale,
        string? legalAuthorityRef)
    {
        if (string.IsNullOrWhiteSpace(legalAuthorityRef))
        {
            throw new InvalidOperationException(
                "Jubilee assessment requires a legal-authority reference. " +
                "Relief eligibility cannot be computed without authority — fail closed.");
        }

        var decisions = obligations.Select(o =>
        {
            var eligible = o.Status is "OUTSTANDING" or "RESTRUCTURED"
                           && reliefCriterion(o);
            return new EligibilityDecision(
                o.ObligationId, eligible,
                eligible
                    ? $"meets criterion: {reliefRationale}"
                    : $"does not meet criterion (status {o.Status})");
        }).ToList();

        return new EligibilitySet(legalAuthorityRef, decisions, RequiresLegalApproval: true);
    }
}
