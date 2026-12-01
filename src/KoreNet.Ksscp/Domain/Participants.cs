namespace KoreNet.Ksscp.Domain;

/// <summary>
/// Every kind of participant the ecosystem may host. KoreNation itself is not a
/// participant above these — it is the trust anchor and neutral delegate between them.
/// </summary>
public enum ParticipantKind
{
    People,
    Country,
    Kingdom,
    TraditionalAuthority,
    CentralBank,
    Treasury,
    Regulator,
    Bank,
    Community,
    Cooperative,
    Ngo,
    Institution,
    Corporate,
    Investor,
    Counterparty
}

/// <summary>A registered sovereign or autonomous participant in the KSSCP.</summary>
public sealed record Participant
{
    public required string ParticipantId { get; init; }
    public required ParticipantKind Kind { get; init; }
    public required string DisplayName { get; init; }
    /// <summary>ISO jurisdiction / legal seat. Never inferred.</summary>
    public required string Jurisdiction { get; init; }
    public string? Lei { get; init; }
    public string? Bic { get; init; }
    /// <summary>AP / participant numbers held by this participant.</summary>
    public IReadOnlyList<string> ApNumbers { get; init; } = Array.Empty<string>();
    public bool IsActive { get; init; } = true;
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;
}
