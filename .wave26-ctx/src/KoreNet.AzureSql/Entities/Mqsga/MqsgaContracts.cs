namespace KoreNet.AzureSql.Entities.Mqsga;

/// <summary>
/// The contract vocabulary of the Master Quantum Sovereign Global Audit
/// (directive §11). String-typed like the Omega contracts so the database can
/// enforce membership with check constraints.
/// </summary>
public static class MqsgaVerdict
{
    /// <summary>Every required control independently verified.</summary>
    public const string Assured = "ASSURED";

    /// <summary>Verified with reservations — findings exist but none block.</summary>
    public const string Qualified = "QUALIFIED";

    /// <summary>Insufficient evidence to conclude either way.</summary>
    public const string Disclaimed = "DISCLAIMED";

    /// <summary>Verification found blocking failures.</summary>
    public const string Adverse = "ADVERSE";

    public static readonly IReadOnlyList<string> All =
        [Assured, Qualified, Disclaimed, Adverse];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>Severity of an audit finding. BLOCKER findings fail the audit outright.</summary>
public static class MqsgaFindingSeverity
{
    public const string Blocker = "BLOCKER";
    public const string High = "HIGH";
    public const string Medium = "MEDIUM";
    public const string Low = "LOW";
    public const string Observation = "OBSERVATION";

    public static readonly IReadOnlyList<string> All =
        [Blocker, High, Medium, Low, Observation];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>Lifecycle of a finding.</summary>
public static class MqsgaFindingStatus
{
    public const string Open = "OPEN";
    public const string Acknowledged = "ACKNOWLEDGED";
    public const string Remediated = "REMEDIATED";
    public const string Waived = "WAIVED";

    public static readonly IReadOnlyList<string> All =
        [Open, Acknowledged, Remediated, Waived];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>Lifecycle of an audit engagement.</summary>
public static class MqsgaEngagementStatus
{
    public const string Open = "OPEN";
    public const string InReview = "IN_REVIEW";
    public const string Concluded = "CONCLUDED";
    public const string Suspended = "SUSPENDED";

    public static readonly IReadOnlyList<string> All =
        [Open, InReview, Concluded, Suspended];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>The outcome of reviewing one evidence item.</summary>
public static class MqsgaReviewOutcome
{
    /// <summary>The artefact checks out: digest, provenance, scope, recency.</summary>
    public const string Verified = "VERIFIED";

    /// <summary>The artefact failed review.</summary>
    public const string Rejected = "REJECTED";

    /// <summary>The artefact does not establish the claim made for it.</summary>
    public const string Insufficient = "INSUFFICIENT";

    public static readonly IReadOnlyList<string> All =
        [Verified, Rejected, Insufficient];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}
