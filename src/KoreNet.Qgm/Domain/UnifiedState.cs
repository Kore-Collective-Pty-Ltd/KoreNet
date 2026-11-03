namespace KoreNet.Qgm.Domain;

/// <summary>
/// Spec §31 — one coherent canonical contextual state for a KoreID. Logical, not
/// centralising (§32): fields carry projections, references and hashes — never
/// copies of authoritative source records, which remain at their source systems.
/// </summary>
public sealed record KoreIdUnifiedState
{
    public required string KoreId { get; init; }
    public TruthClassification IdentityState { get; init; } = TruthClassification.Unknown;
    public string? PassportState { get; init; }
    public string? GenesisState { get; init; }
    public string? EntanglementState { get; init; }
    public string? AwarenessState { get; init; }
    public PresenceState? PresenceState { get; init; }
    public string? ObservationState { get; init; }
    public string? AuthorityState { get; init; }
    public string? TrustState { get; init; }
    public string? PhysicalTopologyState { get; init; }
    public string? LogicalTopologyState { get; init; }
    public string? MonetaryState { get; init; }
    public string? LedgerState { get; init; }
    public string? SettlementState { get; init; }
    public string? RiskState { get; init; }
    public string? EvidenceState { get; init; }
    /// <summary>Source pointers used to build this projection (system → reference).</summary>
    public IReadOnlyDictionary<string, string> SourcePointers { get; init; } =
        new Dictionary<string, string>();
    public DateTimeOffset? LastUnifiedAt { get; init; }
    public string? PolicyVersion { get; init; }
}
