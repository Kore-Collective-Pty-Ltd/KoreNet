namespace KoreNet.Qgm.Domain;

/// <summary>
/// Spec §9 — strongly typed entanglement relationships. A relationship never implies
/// more authority than is explicitly encoded; the set is closed and directional.
/// </summary>
public enum EntanglementRelationshipType
{
    Owns,
    Controls,
    Represents,
    MayAttestFor,
    MayObserve,
    MaySettleFor,
    MayRequestSettlementFor,
    MayPostFor,
    MayCommunicateWith,
    MayAccessLedger,
    MayAccessNostro,
    MayDiscloseTo,
    IsBeneficiaryOf,
    IsSourceOf,
    IsSettlementFor,
    IsEvidenceFor,
    IsDelegatedBy,
    IsTrustedBy,
    IsParticipantOf
}

/// <summary>Lifecycle state of an entanglement.</summary>
public enum EntanglementState
{
    Active,
    Suspended,
    /// <summary>Trust substrate changed; re-attestation required before reliance (§43).</summary>
    RequiresReattestation,
    Revoked
}

/// <summary>
/// Spec §7–§8 — a first-class, KoreID-bearing relationship between two KoreIDs.
/// "Entanglement" is an architectural analogy for cryptographically recorded
/// legitimate relationships — not a claim of quantum mechanics.
/// Every material relationship is itself addressable by an EntanglementKoreId.
/// </summary>
public sealed record EntanglementRecord
{
    public required string EntanglementKoreId { get; init; }
    public required string ParentKoreIdA { get; init; }
    public required string ParentKoreIdB { get; init; }
    public required EntanglementRelationshipType RelationshipType { get; init; }
    public required string Purpose { get; init; }
    public string? TrustAnchorId { get; init; }
    public string? MandateId { get; init; }
    public string? DelegationId { get; init; }
    public string? Jurisdiction { get; init; }
    /// <summary>Facet types the B side may see of A (and vice versa) under this relationship.</summary>
    public IReadOnlySet<KoreIdFacetType> AllowedFacets { get; init; } = new HashSet<KoreIdFacetType>();
    public required DateTimeOffset CreatedAt { get; init; }
    public DateTimeOffset? FirstObservedAt { get; init; }
    public DateTimeOffset? LastObservedAt { get; init; }
    public DateTimeOffset? ValidFrom { get; init; }
    public DateTimeOffset? ValidUntil { get; init; }
    /// <summary>Physical infrastructure path binding (§17), e.g. node/region identifiers.</summary>
    public IReadOnlyList<string> PhysicalPath { get; init; } = Array.Empty<string>();
    /// <summary>Logical transport path binding (§18), e.g. service-bus/api hops.</summary>
    public IReadOnlyList<string> LogicalPath { get; init; } = Array.Empty<string>();
    /// <summary>Monetary pathway binding (§20), e.g. nostro/clearing legs.</summary>
    public IReadOnlyList<string> MonetaryPath { get; init; } = Array.Empty<string>();
    /// <summary>Trust path binding (§19): anchor → mandate → delegation → certificate.</summary>
    public IReadOnlyList<string> TrustPath { get; init; } = Array.Empty<string>();
    /// <summary>Hash of the genesis record establishing this relationship.</summary>
    public string? GenesisHash { get; init; }
    public IReadOnlyList<string> EvidenceRefs { get; init; } = Array.Empty<string>();
    public EntanglementState CurrentState { get; init; } = EntanglementState.Active;

    public bool IsEffective(DateTimeOffset now)
        => CurrentState == EntanglementState.Active
           && (ValidFrom is null || ValidFrom <= now)
           && (ValidUntil is null || ValidUntil > now);
}

/// <summary>
/// Spec §10 — every observation of a relationship is itself an event with its own
/// ObservationKoreId. Observation history is preserved even when the live state
/// changes — observation may change behaviour, never history (§15).
/// </summary>
public sealed record ObservationRecord
{
    public required string ObservationKoreId { get; init; }
    public required string ObserverKoreId { get; init; }
    public required string SubjectKoreId { get; init; }
    public string? EntanglementKoreId { get; init; }
    public required string ObservationType { get; init; }
    public required DateTimeOffset ObservedAt { get; init; }
    public ObservationContext? Context { get; init; }
    public string? MandateId { get; init; }
    public string? Purpose { get; init; }
    public string? Jurisdiction { get; init; }
    public string? TrustState { get; init; }
    public string? DisclosureState { get; init; }
    public string? EvidenceHash { get; init; }
    /// <summary>Free-form outcome: e.g. "POSTED", "SETTLED", "NOT_FOUND".</summary>
    public string? Outcome { get; init; }
    public TruthClassification Classification { get; init; } = TruthClassification.Observed;
}
