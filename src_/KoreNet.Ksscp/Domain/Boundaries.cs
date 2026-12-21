namespace KoreNet.Ksscp.Domain;

/// <summary>
/// Spec §15 — the sovereignty boundary of a participating state. The KSSCP must not
/// cross a reserved power, ever. A power not explicitly delegated remains reserved.
/// </summary>
public sealed record CountrySovereigntyBoundary
{
    public required string CountryId { get; init; }
    public required string Jurisdiction { get; init; }
    public IReadOnlyList<string> CompetentAuthorities { get; init; } = Array.Empty<string>();
    public string? CentralBank { get; init; }
    public string? Treasury { get; init; }
    public IReadOnlyList<string> Regulators { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> ApplicablePolicies { get; init; } = Array.Empty<string>();

    /// <summary>Powers the country reserves absolutely. Never crossable.</summary>
    public IReadOnlySet<string> ReservedPowers { get; init; } = new HashSet<string>();

    /// <summary>Powers the country has explicitly delegated to the ecosystem.</summary>
    public IReadOnlySet<string> DelegatedPowers { get; init; } = new HashSet<string>();

    /// <summary>Powers explicitly recorded as never delegated.</summary>
    public IReadOnlySet<string> NonDelegatedPowers { get; init; } = new HashSet<string>();

    /// <summary>Infrastructure functions KoreNation/KSSCP may perform for this country.</summary>
    public IReadOnlySet<string> PermittedInfrastructureFunctions { get; init; } = new HashSet<string>();

    /// <summary>
    /// A requested power is within the boundary only if it is delegated AND not reserved
    /// AND not recorded as non-delegated. Unlisted powers are treated as reserved —
    /// fail-closed, never assumed.
    /// </summary>
    public bool Permits(string power)
        => DelegatedPowers.Contains(power)
           && !ReservedPowers.Contains(power)
           && !NonDelegatedPowers.Contains(power);
}

/// <summary>
/// Spec §16 — the authority boundary of a participating kingdom or traditional
/// authority. Kingdom participation must never erase or subordinate legitimate
/// traditional structures.
/// </summary>
public sealed record KingdomAuthorityBoundary
{
    public required string KingdomId { get; init; }
    public required string TraditionalAuthority { get; init; }
    public required string RecognisedJurisdiction { get; init; }
    public IReadOnlyList<string> Mandates { get; init; } = Array.Empty<string>();
    public IReadOnlySet<string> CulturalAuthority { get; init; } = new HashSet<string>();
    public IReadOnlySet<string> EconomicAuthority { get; init; } = new HashSet<string>();
    public IReadOnlySet<string> DelegatedFunctions { get; init; } = new HashSet<string>();

    /// <summary>Functions protected from any external action — not crossable.</summary>
    public IReadOnlySet<string> ProtectedFunctions { get; init; } = new HashSet<string>();
    public IReadOnlyList<string> InteroperabilityRequirements { get; init; } = Array.Empty<string>();

    /// <summary>Fail-closed: a function is permitted only if delegated and not protected.</summary>
    public bool Permits(string function)
        => DelegatedFunctions.Contains(function) && !ProtectedFunctions.Contains(function);
}
