using KoreNet.Ksscp.Domain;

namespace KoreNet.Ksscp.Policy;

/// <summary>Denial codes returned by the constitutional guardrail (§56 acceptance codes).</summary>
public static class DenialCodes
{
    public const string SovereigntyBoundary = "SOVEREIGNTY_BOUNDARY";
    public const string NationalAuthorityBoundary = "NATIONAL_AUTHORITY_BOUNDARY";
    public const string KingdomAuthorityBoundary = "KINGDOM_AUTHORITY_BOUNDARY";
    public const string PeopleInterest = "PEOPLE_INTEREST";
    public const string InstitutionalAutonomy = "INSTITUTIONAL_AUTONOMY";
    public const string UndelegatedAuthority = "UNDELEGATED_AUTHORITY";
    public const string NoSovereignCurrencyAuthority = "NO_SOVEREIGN_CURRENCY_AUTHORITY";
    public const string NonOverride = "NON_OVERRIDE";
    public const string NonNeutrality = "NON_NEUTRALITY";
}

public sealed record GuardrailViolation
{
    public required string Code { get; init; }
    public required string Detail { get; init; }
}

public sealed record GuardrailVerdict
{
    public required bool Allowed { get; init; }
    public IReadOnlyList<GuardrailViolation> Violations { get; init; } = Array.Empty<GuardrailViolation>();

    public static GuardrailVerdict Allow() => new() { Allowed = true };
    public static GuardrailVerdict Deny(string code, string detail)
        => new() { Allowed = false, Violations = [new GuardrailViolation { Code = code, Detail = detail }] };
    public static GuardrailVerdict Deny(IEnumerable<GuardrailViolation> violations)
        => new() { Allowed = false, Violations = violations.ToArray() };
}

/// <summary>
/// A policy or action presented for constitutional evaluation (spec §2). Every KSSCP
/// policy, mandate, delegation, settlement policy, treasury policy, node policy and
/// trust relationship is evaluated as one of these.
/// </summary>
public sealed record PolicyEvaluationRequest
{
    public required string PolicyId { get; init; }
    /// <summary>policy | mandate | delegation | settlement | treasury | node | trust</summary>
    public required string PolicyKind { get; init; }
    public required string CorrelationId { get; init; }

    /// <summary>Who is asking — a participant id, or "KORENATION"/"KSSCP".</summary>
    public required string RequestedBy { get; init; }

    public string? TargetCountryId { get; init; }
    public string? TargetKingdomId { get; init; }
    public string? TargetInstitutionId { get; init; }

    /// <summary>Powers this policy would exercise.</summary>
    public IReadOnlySet<string> RequestedPowers { get; init; } = new HashSet<string>();
    /// <summary>Functions this policy would perform (kingdom boundary dimension).</summary>
    public IReadOnlySet<string> RequestedFunctions { get; init; } = new HashSet<string>();
    /// <summary>Operations the policy requests (checked against delegation scopes).</summary>
    public IReadOnlySet<string> RequestedOperations { get; init; } = new HashSet<string>();

    /// <summary>Claims made by the policy/instrument content.</summary>
    public bool ClaimsLegalTender { get; init; }
    public bool ClaimsSovereignCurrency { get; init; }
    public bool ClaimsCentralBankAuthority { get; init; }
    /// <summary>True if the policy purports to bind or override a higher authority.</summary>
    public bool ClaimsOverrideOfHigherAuthority { get; init; }
    /// <summary>True if the policy favours a specific party's interest over others without mandate.</summary>
    public bool FavoursOneParty { get; init; }
    /// <summary>True if the policy compels an institution to act without its own lawful authority.</summary>
    public bool CompelsInstitution { get; init; }

    /// <summary>Delegation claimed to authorise this policy, if any.</summary>
    public string? MandateId { get; init; }
    public string? DelegationId { get; init; }

    /// <summary>
    /// True when a competent authority (central bank / treasury / regulator) has delegated
    /// a monetary-authority function that explicitly covers a currency-related claim.
    /// This is the only path on which currency-adjacent claims may pass §4.
    /// </summary>
    public bool HasCompetentCurrencyDelegation { get; init; }
}
