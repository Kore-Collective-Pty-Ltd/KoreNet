namespace KoreNet.Ksscp.Domain;

/// <summary>Spec §7 — stakeholder groups whose interests policy must account for.</summary>
public enum StakeholderGroup
{
    People,
    NationalGovernment,
    Kingdom,
    TraditionalAuthority,
    Regulator,
    Bank,
    CentralBank,
    Business,
    Community,
    Ngo,
    Cooperative,
    Investor,
    Counterparty,
    TreasuryParticipant
}

/// <summary>A registered material interest of a stakeholder.</summary>
public sealed record StakeholderInterest
{
    public required string InterestId { get; init; }
    public required StakeholderGroup Group { get; init; }
    public required string HolderId { get; init; }
    /// <summary>The policy domain this interest applies to (e.g. "settlement", "data-protection").</summary>
    public required string PolicyDomain { get; init; }
    /// <summary>The interest itself, expressed as a verifiable claim.</summary>
    public required string Claim { get; init; }
    /// <summary>Support or Oppose — opposing positions in the same domain are conflicts.</summary>
    public required InterestPolarity Polarity { get; init; }
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;
    public bool Active { get; init; } = true;
}

public enum InterestPolarity { Support, Oppose }

/// <summary>
/// A material conflict between stakeholder interests. Conflicts are surfaced, never
/// silently resolved — the registry does not pick winners.
/// </summary>
public sealed record InterestConflict
{
    public required string ConflictId { get; init; }
    public required string PolicyDomain { get; init; }
    public required string InterestIdA { get; init; }
    public required string InterestIdB { get; init; }
    public required string HolderA { get; init; }
    public required string HolderB { get; init; }
    public required string Description { get; init; }
    public DateTimeOffset DetectedAt { get; init; } = DateTimeOffset.UtcNow;
}
